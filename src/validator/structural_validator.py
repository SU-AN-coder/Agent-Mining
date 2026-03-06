"""Structural Validator – automated checks on deliverables."""
from datetime import datetime
from typing import Any, Dict

from src.models.task import Task
from src.models.submission import Submission


class StructuralValidator:
    """
    Performs rule-based structural validation as defined in validation_spec.md.
    Checks: submission time, evidence completeness, non-empty, format validity.
    """

    def validate(self, task: Task, submission: Submission) -> Dict[str, Any]:
        checks = []
        all_pass = True

        # S1 – Submission time
        deadline = task.submission_deadline
        submitted = submission.submitted_at
        time_ok = submitted <= deadline if deadline and submitted else True
        checks.append({
            "check_id": "S1",
            "name": "submission_time",
            "passed": time_ok,
            "detail": (
                f"Submitted at {submitted.isoformat()}, "
                f"deadline is {deadline.isoformat()}"
                if deadline and submitted
                else "No deadline or submission time"
            ),
        })
        if not time_ok:
            all_pass = False

        # S2 – Evidence completeness
        eval_spec = task.eval_spec or {}
        required = eval_spec.get("evidence_requirements", [])
        deliverables = submission.deliverables or {}
        missing = [r for r in required if r not in deliverables]
        evidence_ok = len(missing) == 0
        checks.append({
            "check_id": "S2",
            "name": "evidence_completeness",
            "passed": evidence_ok,
            "detail": (
                f"All required evidence types present: {', '.join(required)}"
                if evidence_ok
                else f"Missing evidence: {', '.join(missing)}"
            ),
        })
        if not evidence_ok:
            all_pass = False

        # S3 – Evidence non-empty
        empty_items = []
        for r in required:
            val = deliverables.get(r)
            if val is None or val == "" or val == [] or val == {}:
                empty_items.append(r)
        non_empty_ok = len(empty_items) == 0
        checks.append({
            "check_id": "S3",
            "name": "evidence_non_empty",
            "passed": non_empty_ok,
            "detail": (
                "All evidence items are non-empty"
                if non_empty_ok
                else f"Empty evidence items: {', '.join(empty_items)}"
            ),
        })
        if not non_empty_ok:
            all_pass = False

        # S4 – Format valid (deliverables must be a dict)
        format_ok = isinstance(deliverables, dict)
        checks.append({
            "check_id": "S4",
            "name": "format_valid",
            "passed": format_ok,
            "detail": (
                "Deliverables is a valid JSON object"
                if format_ok
                else "Deliverables is not a valid JSON object"
            ),
        })
        if not format_ok:
            all_pass = False

        return {
            "structural_pass": all_pass,
            "checks": checks,
        }
