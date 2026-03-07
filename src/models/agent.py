"""Agent ORM model."""
from sqlalchemy import Column, String, Text, DateTime, JSON
from src.config import utcnow
from src.database import Base


class Agent(Base):
    __tablename__ = "agents"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    role = Column(String, nullable=True)  # default role hint
    description = Column(Text, nullable=True)  # agent description / purpose
    capabilities = Column(JSON, nullable=True)  # list of capabilities
    status = Column(String, nullable=False, default="idle")  # idle / working / offline

    created_at = Column(DateTime, default=utcnow)
