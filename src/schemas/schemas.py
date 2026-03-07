"""Pydantic schemas for request / response validation."""
from __future__ import annotations

import math
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, model_validator


# ── Scoring rubric item ──────────────────────────────────────────────────────

class ScoringDimension(BaseModel):
    dimension: str
    weight: float = Field(..., ge=0.0, le=1.0)


class EvalSpec(BaseModel):
    acceptance_criteria: List[str] = []
    evidence_requirements: List[str] = []
    scoring_rubric: List[ScoringDimension] = []

    @model_validator(mode="after")
    def _rubric_weights_sum_to_one(self) -> "EvalSpec":
        if self.scoring_rubric:
            total = sum(d.weight for d in self.scoring_rubric)
            if not math.isclose(total, 1.0, abs_tol=1e-4):
                raise ValueError(
                    f"scoring_rubric weights must sum to 1.0, got {total:.4f}"
                )
        return self


# ── Task ──────────────────────────────────────────────────────────────────────

class TaskCreate(BaseModel):
    id: str = Field(..., description="Unique task ID")
    title: str
    description: str
    task_type: str = "general"
    deliverables: List[str] = []
    budget: float = Field(..., gt=0)
    min_score_threshold: float = Field(0.6, ge=0.0, le=1.0)
    role_weights: Dict[str, float] = {}
    submission_deadline: datetime
    tiebreaker_rule: str = "earliest_submission"
    eval_spec: EvalSpec = EvalSpec()
    publisher_id: Optional[str] = None

    @model_validator(mode="after")
    def _role_weights_sum_to_one(self) -> "TaskCreate":
        if self.role_weights:
            total = sum(self.role_weights.values())
            if not math.isclose(total, 1.0, abs_tol=1e-4):
                raise ValueError(
                    f"role_weights must sum to 1.0, got {total:.4f}"
                )
            if any(v < 0 for v in self.role_weights.values()):
                raise ValueError("role_weights values must be non-negative")
        return self


class TaskResponse(BaseModel):
    id: str
    title: str
    description: str
    task_type: str
    deliverables: List[str]
    budget: float
    min_score_threshold: float
    role_weights: Dict[str, float]
    submission_deadline: datetime
    tiebreaker_rule: str
    eval_spec: Dict[str, Any]
    status: str
    publisher_id: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── Agent ─────────────────────────────────────────────────────────────────────

class AgentInfo(BaseModel):
    id: str
    name: str
    role: str
    description: Optional[str] = None
    capabilities: Optional[List[str]] = None
    status: str = "idle"


# ── Team ──────────────────────────────────────────────────────────────────────

class TeamAgentCreate(BaseModel):
    agent_id: str
    agent_name: str
    role: str  # planner / builder_data / builder_dashboard / reviewer / integrator


class TeamCreate(BaseModel):
    name: str
    agents: List[TeamAgentCreate] = Field(..., min_length=1)


class TeamAgentResponse(BaseModel):
    agent_id: str
    role: str

    model_config = {"from_attributes": True}


class TeamResponse(BaseModel):
    id: str
    task_id: str
    name: str
    members: List[TeamAgentResponse]
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Submission ────────────────────────────────────────────────────────────────

class SubmissionCreate(BaseModel):
    deliverables: Dict[str, Any]
    contribution_split: Optional[Dict[str, float]] = None

    @model_validator(mode="after")
    def _validate_contribution_split(self) -> "SubmissionCreate":
        if self.contribution_split is not None:
            # All values must be non-negative
            if any(v < 0 for v in self.contribution_split.values()):
                raise ValueError("contribution_split values must be non-negative")
            # Must sum to 1.0
            total = sum(self.contribution_split.values())
            if not math.isclose(total, 1.0, abs_tol=1e-4):
                raise ValueError(
                    f"contribution_split must sum to 1.0, got {total:.4f}"
                )
        return self


class SubmissionResponse(BaseModel):
    id: str
    task_id: str
    team_id: str
    deliverables: Dict[str, Any]
    contribution_split: Optional[Dict[str, float]]
    submitted_at: datetime

    model_config = {"from_attributes": True}


# ── Validation ────────────────────────────────────────────────────────────────

class ValidationReportResponse(BaseModel):
    id: str
    submission_id: str
    task_id: str
    team_id: str
    structural_pass: bool
    structural_details: Optional[Dict[str, Any]]
    semantic_score: float
    semantic_details: Optional[Dict[str, Any]]
    validation_method: Optional[str]
    final_score: float
    validated_at: datetime

    model_config = {"from_attributes": True}


# ── Settlement / Result ───────────────────────────────────────────────────────

class TaskResultResponse(BaseModel):
    task_id: str
    status: str
    winner_team_id: Optional[str] = None
    winner_score: Optional[float] = None
    all_scores: List[Dict[str, Any]] = []
    reward_distribution: List[Dict[str, Any]] = []


# ── Reward Ledger ─────────────────────────────────────────────────────────────

class RewardLedgerResponse(BaseModel):
    id: str
    task_id: str
    team_id: Optional[str]
    agent_id: Optional[str]
    role: Optional[str]
    amount: float
    reward_type: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AgentEarningsResponse(BaseModel):
    agent_id: str
    total_earnings: float
    records: List[RewardLedgerResponse]
