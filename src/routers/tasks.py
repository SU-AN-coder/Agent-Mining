"""Task management API routes."""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from src.database import get_db
from src.schemas.schemas import TaskCreate, TaskResponse
from src.services import task_service

router = APIRouter(prefix="/tasks", tags=["Tasks"])


@router.post("", response_model=TaskResponse, status_code=201)
def create_task(data: TaskCreate, db: Session = Depends(get_db)):
    """Publish a new task with a Problem Template."""
    existing = task_service.get_task(db, data.id)
    if existing:
        raise HTTPException(400, f"Task {data.id} already exists")
    try:
        task = task_service.create_task(db, data)
        return task
    except Exception as e:
        raise HTTPException(400, str(e))


@router.get("", response_model=List[TaskResponse])
def list_tasks(
    status: Optional[str] = Query(None, description="Filter by status"),
    db: Session = Depends(get_db),
):
    """List all tasks, optionally filtered by status."""
    return task_service.list_tasks(db, status)


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(task_id: str, db: Session = Depends(get_db)):
    """Get task details and current status."""
    task = task_service.get_task(db, task_id)
    if not task:
        raise HTTPException(404, f"Task {task_id} not found")
    return task
