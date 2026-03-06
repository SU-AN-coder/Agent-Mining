"""ValidationReport ORM model."""
from datetime import datetime

from sqlalchemy import Column, String, Float, Boolean, DateTime, ForeignKey, JSON
from src.database import Base


class ValidationReport(Base):
    __tablename__ = "validation_reports"

    id = Column(String, primary_key=True)
    submission_id = Column(String, ForeignKey("submissions.id"), nullable=False)
    task_id = Column(String, ForeignKey("tasks.id"), nullable=False)
    team_id = Column(String, ForeignKey("teams.id"), nullable=False)

    # Structural
    structural_pass = Column(Boolean, nullable=False, default=False)
    structural_details = Column(JSON, nullable=True)

    # Semantic
    semantic_score = Column(Float, nullable=False, default=0.0)
    semantic_details = Column(JSON, nullable=True)
    validation_method = Column(String, nullable=True)  # "llm" or "rule_engine"

    # Final
    final_score = Column(Float, nullable=False, default=0.0)

    validated_at = Column(DateTime, default=datetime.utcnow)
