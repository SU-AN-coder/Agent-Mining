"""Validation & Settlement API routes."""
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.database import get_db
from src.schemas.schemas import ValidationReportResponse, TaskResultResponse
from src.services.settlement_service import validate_task, settle_task, get_task_result
from src.validator.structural_validator import StructuralValidator
from src.validator.semantic_validator import SemanticValidator

router = APIRouter(prefix="/tasks/{task_id}", tags=["Validation & Settlement"])


@router.post("/validate", response_model=List[ValidationReportResponse])
def run_validation(task_id: str, db: Session = Depends(get_db)):
    """Trigger validation for all submissions of a task."""
    try:
        sv = StructuralValidator()
        sem = SemanticValidator()
        reports = validate_task(db, task_id, sv, sem)
        return reports
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/settle")
def run_settlement(task_id: str, db: Session = Depends(get_db)):
    """Execute settlement: pick winner and distribute rewards."""
    try:
        result = settle_task(db, task_id)
        return result
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.get("/result", response_model=TaskResultResponse)
def get_result(task_id: str, db: Session = Depends(get_db)):
    """Get the final result of a task."""
    try:
        result = get_task_result(db, task_id)
        return result
    except ValueError as e:
        raise HTTPException(404, str(e))
