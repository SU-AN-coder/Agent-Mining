"""Task management service."""
from datetime import datetime
from typing import List, Optional

from sqlalchemy.orm import Session

from src.models.task import Task, TaskStatus
from src.schemas.schemas import TaskCreate


def create_task(db: Session, data: TaskCreate) -> Task:
    """Create a new task from a Problem Template."""
    task = Task(
        id=data.id,
        title=data.title,
        description=data.description,
        task_type=data.task_type,
        deliverables=data.deliverables,
        budget=data.budget,
        min_score_threshold=data.min_score_threshold,
        role_weights=data.role_weights,
        submission_deadline=data.submission_deadline,
        tiebreaker_rule=data.tiebreaker_rule,
        eval_spec=data.eval_spec.model_dump(),
        status=TaskStatus.OPEN,  # MVP: directly OPEN on creation
        publisher_id=data.publisher_id,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def list_tasks(db: Session, status: Optional[str] = None) -> List[Task]:
    """List all tasks, optionally filtered by status."""
    q = db.query(Task)
    if status:
        q = q.filter(Task.status == status)
    return q.order_by(Task.created_at.desc()).all()


def get_task(db: Session, task_id: str) -> Optional[Task]:
    """Get a single task by ID."""
    return db.query(Task).filter(Task.id == task_id).first()


def update_task_status(db: Session, task_id: str, new_status: TaskStatus) -> Task:
    """Transition a task to a new lifecycle status."""
    task = get_task(db, task_id)
    if not task:
        raise ValueError(f"Task {task_id} not found")

    # Enforce valid transitions
    valid = {
        TaskStatus.PUBLISHED: [TaskStatus.OPEN],
        TaskStatus.OPEN: [TaskStatus.CLOSED],
        TaskStatus.CLOSED: [TaskStatus.VALIDATING],
        TaskStatus.VALIDATING: [TaskStatus.SETTLED],
    }
    allowed = valid.get(TaskStatus(task.status), [])
    if new_status not in allowed:
        raise ValueError(
            f"Invalid transition: {task.status} → {new_status}. "
            f"Allowed: {[s.value for s in allowed]}"
        )

    task.status = new_status
    task.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(task)
    return task
