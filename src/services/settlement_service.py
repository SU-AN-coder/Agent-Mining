"""Validation & Settlement service."""
import uuid
from collections import Counter
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from src.config import WINNER_SHARE, VALIDATOR_SHARE, PROTOCOL_SHARE, utcnow
from src.agents.reviewer import ReviewerAgent
from src.models.task import Task, TaskStatus
from src.models.submission import Submission
from src.models.validation_report import ValidationReport
from src.models.reward_ledger import RewardLedger, RewardType
from src.models.team import Team, TeamAgent
from src.services.task_service import update_task_status


def _compute_server_reviewer_score(task: Task, sub: Submission) -> tuple[float, Dict[str, Any]]:
    """Compute reviewer score on the server side (not from client-provided report)."""
    deliverables = sub.deliverables or {}

    source = deliverables.get("source_code", [])
    source_files = source if isinstance(source, list) else [{"filename": "source.txt", "content": str(source)}]

    synthetic_builder_output = {
        "source_files": source_files,
        "sample_output_data": deliverables.get("sample_output_data", {}),
        "execution_log": deliverables.get("execution_log", ""),
    }

    reviewer = ReviewerAgent(agent_id="validator_reviewer", name="Validator Reviewer")
    report = reviewer.execute({
        "builder_outputs": [synthetic_builder_output],
        "eval_spec": task.eval_spec or {},
    })

    dim_scores = report.get("dimension_scores", [])
    numeric = [
        float(item.get("score"))
        for item in dim_scores
        if isinstance(item, dict) and isinstance(item.get("score"), (int, float))
    ]
    if numeric:
        score = sum(numeric) / len(numeric)
    else:
        score = 0.75 if report.get("approved") else 0.35

    return max(0.0, min(1.0, round(score, 4))), report


def validate_task(
    db: Session,
    task_id: str,
    structural_validator,
    semantic_validator,
) -> List[ValidationReport]:
    """Run validation on all submissions of a task."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise ValueError(f"Task {task_id} not found")

    # Spec requires task to be CLOSED before validation
    if TaskStatus(task.status) != TaskStatus.CLOSED:
        raise ValueError(
            f"Task must be CLOSED to validate, current: {task.status}. "
            f"Lifecycle: PUBLISHED → OPEN → CLOSED → VALIDATING → SETTLED"
        )

    update_task_status(db, task_id, TaskStatus.VALIDATING)

    submissions = (
        db.query(Submission)
        .filter(Submission.task_id == task_id)
        .order_by(Submission.submitted_at.asc())
        .all()
    )

    reports: List[ValidationReport] = []
    for sub in submissions:
        # Structural check
        structural_result = structural_validator.validate(task, sub)
        structural_pass = structural_result["structural_pass"]

        # Semantic check (only if structural passed)
        if structural_pass:
            semantic_result = semantic_validator.validate(task, sub)
            validator_semantic_score = float(semantic_result.get("weighted_score", 0.0))
            reviewer_score, reviewer_report = _compute_server_reviewer_score(task, sub)

            semantic_score = round(
                0.8 * validator_semantic_score + 0.2 * reviewer_score,
                4,
            )
            semantic_details = semantic_result
            semantic_details["validator_semantic_score"] = round(validator_semantic_score, 4)
            semantic_details["reviewer_score"] = round(reviewer_score, 4)
            semantic_details["blended_semantic_score"] = semantic_score
            semantic_details["reviewer_source"] = "server_recomputed"
            semantic_details["reviewer_report"] = reviewer_report
            semantic_details["blend_weights"] = {
                "validator": 0.8,
                "reviewer": 0.2,
            }
            method = f"{semantic_result.get('method', 'rule_engine')}+reviewer"
        else:
            semantic_score = 0.0
            semantic_details = {"skipped": True, "reason": "structural validation failed"}
            method = "skipped"

        final_score = (1 if structural_pass else 0) * semantic_score

        report = ValidationReport(
            id=f"vr_{uuid.uuid4().hex[:8]}",
            submission_id=sub.id,
            task_id=task_id,
            team_id=sub.team_id,
            structural_pass=structural_pass,
            structural_details=structural_result,
            semantic_score=semantic_score,
            semantic_details=semantic_details,
            validation_method=method,
            final_score=final_score,
            validated_at=utcnow(),
        )
        db.add(report)
        reports.append(report)

    db.commit()
    for r in reports:
        db.refresh(r)
    return reports


def settle_task(db: Session, task_id: str) -> Dict[str, Any]:
    """Settle a validated task: pick winner, distribute rewards."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise ValueError(f"Task {task_id} not found")
    if TaskStatus(task.status) != TaskStatus.VALIDATING:
        raise ValueError(f"Task must be VALIDATING to settle, current: {task.status}")

    reports = (
        db.query(ValidationReport)
        .filter(ValidationReport.task_id == task_id)
        .all()
    )

    if not reports:
        raise ValueError("No validation reports found")

    # Sort by final_score desc, then by submitted_at asc (tiebreaker)
    submissions_map = {
        s.id: s
        for s in db.query(Submission).filter(Submission.task_id == task_id).all()
    }

    sorted_reports = sorted(
        reports,
        key=lambda r: (
            -r.final_score,
            submissions_map[r.submission_id].submitted_at,
        ),
    )

    best = sorted_reports[0]
    budget = task.budget
    min_threshold = task.min_score_threshold

    result: Dict[str, Any] = {
        "task_id": task_id,
        "all_scores": [],
        "reward_distribution": [],
    }

    for r in sorted_reports:
        result["all_scores"].append({
            "team_id": r.team_id,
            "submission_id": r.submission_id,
            "final_score": r.final_score,
            "submitted_at": submissions_map[r.submission_id].submitted_at.isoformat(),
        })

    if best.final_score >= min_threshold:
        # Winner exists
        team_pool = budget * WINNER_SHARE * best.final_score
        validator_fee = budget * VALIDATOR_SHARE
        protocol_fee = budget * PROTOCOL_SHARE

        result["winner_team_id"] = best.team_id
        result["winner_score"] = best.final_score

        # Distribute within team
        winner_sub = submissions_map[best.submission_id]
        team_agents = (
            db.query(TeamAgent).filter(TeamAgent.team_id == best.team_id).all()
        )

        if winner_sub.contribution_split:
            # Use declared split
            for agent_id, ratio in winner_sub.contribution_split.items():
                agent_reward = team_pool * ratio
                ta = next((a for a in team_agents if a.agent_id == agent_id), None)
                role = ta.role if ta else "unknown"
                ledger = RewardLedger(
                    id=f"rl_{uuid.uuid4().hex[:8]}",
                    task_id=task_id,
                    team_id=best.team_id,
                    agent_id=agent_id,
                    role=role,
                    amount=round(agent_reward, 4),
                    reward_type=RewardType.TEAM_REWARD,
                )
                db.add(ledger)
                result["reward_distribution"].append({
                    "agent_id": agent_id,
                    "role": role,
                    "amount": round(agent_reward, 4),
                    "type": "team_reward",
                })
        else:
            # Use role_weights from task
            role_weights = task.role_weights or {}

            # Map each agent role to its weight key (builder_* → builder)
            def _weight_key(role: str) -> str:
                if role.startswith("builder"):
                    return "builder"
                return role

            # Count agents sharing each weight key to split proportionally
            key_counts = Counter(_weight_key(ta.role) for ta in team_agents)

            for ta in team_agents:
                wk = _weight_key(ta.role)
                base_weight = role_weights.get(wk, 0.0)
                # Split weight evenly among agents sharing the same key
                share_count = key_counts[wk]
                weight = base_weight / share_count if share_count > 0 else 0.0
                agent_reward = team_pool * weight
                ledger = RewardLedger(
                    id=f"rl_{uuid.uuid4().hex[:8]}",
                    task_id=task_id,
                    team_id=best.team_id,
                    agent_id=ta.agent_id,
                    role=ta.role,
                    amount=round(agent_reward, 4),
                    reward_type=RewardType.TEAM_REWARD,
                )
                db.add(ledger)
                result["reward_distribution"].append({
                    "agent_id": ta.agent_id,
                    "role": ta.role,
                    "amount": round(agent_reward, 4),
                    "type": "team_reward",
                })

        # Validator fee
        db.add(RewardLedger(
            id=f"rl_{uuid.uuid4().hex[:8]}",
            task_id=task_id,
            team_id=None,
            agent_id="validator",
            role="validator",
            amount=round(validator_fee, 4),
            reward_type=RewardType.VALIDATOR_FEE,
        ))
        result["reward_distribution"].append({
            "agent_id": "validator",
            "role": "validator",
            "amount": round(validator_fee, 4),
            "type": "validator_fee",
        })

        # Protocol fee
        db.add(RewardLedger(
            id=f"rl_{uuid.uuid4().hex[:8]}",
            task_id=task_id,
            team_id=None,
            agent_id="protocol",
            role="protocol",
            amount=round(protocol_fee, 4),
            reward_type=RewardType.PROTOCOL_FEE,
        ))
        result["reward_distribution"].append({
            "agent_id": "protocol",
            "role": "protocol",
            "amount": round(protocol_fee, 4),
            "type": "protocol_fee",
        })
    else:
        # No qualified submission → refund
        result["winner_team_id"] = None
        result["winner_score"] = best.final_score
        db.add(RewardLedger(
            id=f"rl_{uuid.uuid4().hex[:8]}",
            task_id=task_id,
            team_id=None,
            agent_id=task.publisher_id or "publisher",
            role="publisher",
            amount=round(budget, 4),
            reward_type=RewardType.REFUND,
        ))
        result["reward_distribution"].append({
            "agent_id": task.publisher_id or "publisher",
            "role": "publisher",
            "amount": round(budget, 4),
            "type": "refund",
        })

    # Transition to SETTLED
    update_task_status(db, task_id, TaskStatus.SETTLED)
    db.commit()

    result["status"] = "SETTLED"
    return result


def get_task_result(db: Session, task_id: str) -> Dict[str, Any]:
    """Get the final result of a settled task."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise ValueError(f"Task {task_id} not found")

    reports = (
        db.query(ValidationReport)
        .filter(ValidationReport.task_id == task_id)
        .all()
    )

    submissions_map = {
        s.id: s
        for s in db.query(Submission).filter(Submission.task_id == task_id).all()
    }

    all_scores = []
    for r in reports:
        all_scores.append({
            "team_id": r.team_id,
            "submission_id": r.submission_id,
            "final_score": r.final_score,
            "semantic_score": r.semantic_score,
            "structural_pass": r.structural_pass,
            "submitted_at": submissions_map[r.submission_id].submitted_at.isoformat()
            if r.submission_id in submissions_map else None,
        })

    ledger_records = (
        db.query(RewardLedger).filter(RewardLedger.task_id == task_id).all()
    )

    reward_distribution = []
    for lr in ledger_records:
        reward_distribution.append({
            "agent_id": lr.agent_id,
            "team_id": lr.team_id,
            "role": lr.role,
            "amount": lr.amount,
            "type": lr.reward_type.value if hasattr(lr.reward_type, 'value') else lr.reward_type,
        })

    # Determine winner with the same tie-break rule as settlement:
    # highest final_score, then earliest submission.
    winner = None
    winner_score = None
    if reports:
        sorted_reports = sorted(
            reports,
            key=lambda r: (
                -r.final_score,
                submissions_map.get(r.submission_id).submitted_at
                if submissions_map.get(r.submission_id) else datetime.max,
            ),
        )
        best = sorted_reports[0]
        if best.final_score >= task.min_score_threshold:
            winner = best.team_id
            winner_score = best.final_score

    return {
        "task_id": task_id,
        "status": task.status.value if hasattr(task.status, 'value') else task.status,
        "winner_team_id": winner,
        "winner_score": winner_score,
        "all_scores": all_scores,
        "reward_distribution": reward_distribution,
    }
