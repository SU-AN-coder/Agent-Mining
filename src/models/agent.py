"""Agent ORM model."""
from datetime import datetime

from sqlalchemy import Column, String, DateTime
from src.database import Base


class Agent(Base):
    __tablename__ = "agents"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    role = Column(String, nullable=True)  # default role hint

    created_at = Column(DateTime, default=datetime.utcnow)
