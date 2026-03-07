"""Team & Submission service."""
import uuid
from typing import List, Optional

from sqlalchemy.orm import Session

from src.config import utcnow
from src.models.agent import Agent
from src.models.team import Team, TeamAgent
from src.models.submission import Submission
from src.models.task import Task, TaskStatus
from src.schemas.schemas import TeamCreate, SubmissionCreate


def register_team(db: Session, task_id: str, data: TeamCreate) -> Team:
    """Register a new team for a task."""
    # Verify task exists and is OPEN
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise ValueError(f"Task {task_id} not found")
    if TaskStatus(task.status) != TaskStatus.OPEN:
        raise ValueError(f"Task is {task.status}, must be OPEN to register teams")

    team_id = f"team_{uuid.uuid4().hex[:8]}"
    team = Team(id=team_id, task_id=task_id, name=data.name, created_at=utcnow())
    db.add(team)

    for ag in data.agents:
        # Upsert agent record
        agent = db.query(Agent).filter(Agent.id == ag.agent_id).first()
        if not agent:
            agent = Agent(id=ag.agent_id, name=ag.agent_name, role=ag.role)
            db.add(agent)

        # Check: same agent cannot join multiple teams for the same task
        exists = (
            db.query(TeamAgent)
            .join(Team)
            .filter(Team.task_id == task_id, TeamAgent.agent_id == ag.agent_id)
            .first()
        )
        if exists:
            db.rollback()
            raise ValueError(
                f"Agent {ag.agent_id} already in another team for task {task_id}"
            )

        ta = TeamAgent(
            id=f"ta_{uuid.uuid4().hex[:8]}",
            team_id=team_id,
            agent_id=ag.agent_id,
            role=ag.role,
        )
        db.add(ta)

    db.commit()
    db.refresh(team)
    return team


def submit_deliverables(
    db: Session, task_id: str, team_id: str, data: SubmissionCreate
) -> Submission:
    """Team submits deliverables for a task."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise ValueError(f"Task {task_id} not found")
    if TaskStatus(task.status) != TaskStatus.OPEN:
        raise ValueError(f"Task is {task.status}, must be OPEN to submit")

    now = utcnow()
    if task.submission_deadline and now > task.submission_deadline:
        raise ValueError(
            "Submission deadline has passed: "
            f"submitted_at={now.isoformat()}, "
            f"deadline={task.submission_deadline.isoformat()}"
        )

    team = db.query(Team).filter(Team.id == team_id, Team.task_id == task_id).first()
    if not team:
        raise ValueError(f"Team {team_id} not found for task {task_id}")

    # Prevent duplicate submission from the same team
    existing_sub = (
        db.query(Submission)
        .filter(Submission.task_id == task_id, Submission.team_id == team_id)
        .first()
    )
    if existing_sub:
        raise ValueError(
            f"Team {team_id} has already submitted for task {task_id} "
            f"(submission {existing_sub.id})"
        )

    # Validate contribution_split keys belong to team members
    if data.contribution_split is not None:
        team_agents = (
            db.query(TeamAgent).filter(TeamAgent.team_id == team_id).all()
        )
        member_ids = {ta.agent_id for ta in team_agents}
        invalid_ids = set(data.contribution_split.keys()) - member_ids
        if invalid_ids:
            raise ValueError(
                f"contribution_split contains agent(s) not in this team: {invalid_ids}"
            )

    sub_id = f"sub_{uuid.uuid4().hex[:8]}"
    sub = Submission(
        id=sub_id,
        task_id=task_id,
        team_id=team_id,
        deliverables=data.deliverables,
        contribution_split=data.contribution_split,
        submitted_at=now,
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return sub


def get_submissions(db: Session, task_id: str) -> List[Submission]:
    """Get all submissions for a task."""
    return (
        db.query(Submission)
        .filter(Submission.task_id == task_id)
        .order_by(Submission.submitted_at.asc())
        .all()
    )


def get_teams_for_task(db: Session, task_id: str) -> List[Team]:
    """Get all teams registered for a task."""
    return db.query(Team).filter(Team.task_id == task_id).all()
