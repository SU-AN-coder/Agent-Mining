"""Reward Ledger service."""
from typing import List

from sqlalchemy.orm import Session

from src.models.reward_ledger import RewardLedger


def get_all_ledger_records(db: Session) -> List[RewardLedger]:
    """Return all reward ledger records."""
    return db.query(RewardLedger).order_by(RewardLedger.created_at.desc()).all()


def get_agent_earnings(db: Session, agent_id: str):
    """Return earnings summary for a specific agent."""
    records = (
        db.query(RewardLedger)
        .filter(RewardLedger.agent_id == agent_id)
        .order_by(RewardLedger.created_at.desc())
        .all()
    )
    total = sum(r.amount for r in records)
    return {"agent_id": agent_id, "total_earnings": total, "records": records}
