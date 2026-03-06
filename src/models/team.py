"""Team & TeamAgent ORM models."""
from datetime import datetime

from sqlalchemy import Column, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from src.database import Base


class Team(Base):
    __tablename__ = "teams"

    id = Column(String, primary_key=True)
    task_id = Column(String, ForeignKey("tasks.id"), nullable=False)
    name = Column(String, nullable=False)

    created_at = Column(DateTime, default=datetime.utcnow)

    members = relationship("TeamAgent", back_populates="team", cascade="all, delete-orphan")


class TeamAgent(Base):
    __tablename__ = "team_agents"

    id = Column(String, primary_key=True)
    team_id = Column(String, ForeignKey("teams.id"), nullable=False)
    agent_id = Column(String, ForeignKey("agents.id"), nullable=False)
    role = Column(String, nullable=False)  # planner / builder_data / builder_dashboard / reviewer / integrator

    team = relationship("Team", back_populates="members")
