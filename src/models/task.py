"""Task ORM model."""
import enum
from datetime import datetime

from sqlalchemy import Column, String, Float, Text, DateTime, Enum, JSON
from src.database import Base


class TaskStatus(str, enum.Enum):
    PUBLISHED = "PUBLISHED"
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    VALIDATING = "VALIDATING"
    SETTLED = "SETTLED"


class Task(Base):
    __tablename__ = "tasks"

    id = Column(String, primary_key=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    task_type = Column(String, nullable=False, default="general")

    # Deliverables – stored as JSON list of strings
    deliverables = Column(JSON, nullable=False, default=list)

    # Economics
    budget = Column(Float, nullable=False)
    min_score_threshold = Column(Float, nullable=False, default=0.6)
    role_weights = Column(JSON, nullable=False, default=dict)

    # Scheduling
    submission_deadline = Column(DateTime, nullable=False)
    tiebreaker_rule = Column(String, nullable=False, default="earliest_submission")

    # Eval spec
    eval_spec = Column(JSON, nullable=False, default=dict)

    # Lifecycle
    status = Column(Enum(TaskStatus), nullable=False, default=TaskStatus.PUBLISHED)
    publisher_id = Column(String, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
