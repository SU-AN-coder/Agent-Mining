"""RewardLedger ORM model."""
import enum
from datetime import datetime

from sqlalchemy import Column, String, Float, DateTime, ForeignKey, Enum
from src.database import Base


class RewardType(str, enum.Enum):
    TEAM_REWARD = "team_reward"
    VALIDATOR_FEE = "validator_fee"
    PROTOCOL_FEE = "protocol_fee"
    REFUND = "refund"


class RewardLedger(Base):
    __tablename__ = "reward_ledger"

    id = Column(String, primary_key=True)
    task_id = Column(String, ForeignKey("tasks.id"), nullable=False)
    team_id = Column(String, nullable=True)
    agent_id = Column(String, nullable=True)
    role = Column(String, nullable=True)
    amount = Column(Float, nullable=False)
    reward_type = Column(Enum(RewardType), nullable=False)

    created_at = Column(DateTime, default=datetime.utcnow)
