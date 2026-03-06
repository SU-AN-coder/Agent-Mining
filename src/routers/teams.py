"""Team & Submission API routes."""
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.database import get_db
from src.schemas.schemas import (
    TeamCreate,
    TeamResponse,
    TeamAgentResponse,
    SubmissionCreate,
    SubmissionResponse,
)
from src.services import team_service

router = APIRouter(prefix="/tasks/{task_id}", tags=["Teams & Submissions"])


@router.post("/teams", response_model=TeamResponse, status_code=201)
def register_team(task_id: str, data: TeamCreate, db: Session = Depends(get_db)):
    """Register a new team for a task."""
    try:
        team = team_service.register_team(db, task_id, data)
        return TeamResponse(
            id=team.id,
            task_id=team.task_id,
            name=team.name,
            members=[
                TeamAgentResponse(agent_id=m.agent_id, role=m.role)
                for m in team.members
            ],
            created_at=team.created_at,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post(
    "/teams/{team_id}/submit",
    response_model=SubmissionResponse,
    status_code=201,
)
def submit_deliverables(
    task_id: str,
    team_id: str,
    data: SubmissionCreate,
    db: Session = Depends(get_db),
):
    """Submit deliverables for a task."""
    try:
        sub = team_service.submit_deliverables(db, task_id, team_id, data)
        return sub
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.get("/submissions", response_model=List[SubmissionResponse])
def list_submissions(task_id: str, db: Session = Depends(get_db)):
    """List all submissions for a task."""
    return team_service.get_submissions(db, task_id)
