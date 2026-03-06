"""Reward Ledger API routes."""
from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.database import get_db
from src.schemas.schemas import RewardLedgerResponse, AgentEarningsResponse
from src.services.ledger_service import get_all_ledger_records, get_agent_earnings

router = APIRouter(tags=["Reward Ledger"])


@router.get("/ledger", response_model=List[RewardLedgerResponse])
def list_ledger(db: Session = Depends(get_db)):
    """View all settlement records."""
    records = get_all_ledger_records(db)
    return records


@router.get("/ledger/agents/{agent_id}", response_model=AgentEarningsResponse)
def agent_earnings(agent_id: str, db: Session = Depends(get_db)):
    """View historical earnings for a specific agent."""
    data = get_agent_earnings(db, agent_id)
    return data
