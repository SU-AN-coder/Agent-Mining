"""Submission ORM model."""
from datetime import datetime

from sqlalchemy import Column, String, DateTime, ForeignKey, JSON
from src.database import Base


class Submission(Base):
    __tablename__ = "submissions"

    id = Column(String, primary_key=True)
    task_id = Column(String, ForeignKey("tasks.id"), nullable=False)
    team_id = Column(String, ForeignKey("teams.id"), nullable=False)

    # The actual deliverables – JSON blob
    deliverables = Column(JSON, nullable=False, default=dict)

    # Optional: team-declared contribution split  { agent_id: ratio }
    contribution_split = Column(JSON, nullable=True)

    submitted_at = Column(DateTime, default=datetime.utcnow)
