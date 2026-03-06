"""Pydantic schemas for request / response validation."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ── Scoring rubric item ──────────────────────────────────────────────────────

class ScoringDimension(BaseModel):
    dimension: str
    weight: float


class EvalSpec(BaseModel):
    acceptance_criteria: List[str] = []
    evidence_requirements: List[str] = []
    scoring_rubric: List[ScoringDimension] = []


# ── Task ──────────────────────────────────────────────────────────────────────

class TaskCreate(BaseModel):
    id: str = Field(..., description="Unique task ID")
    title: str
    description: str
    task_type: str = "general"
    deliverables: List[str] = []
    budget: float
    min_score_threshold: float = 0.6
    role_weights: Dict[str, float] = {}
    submission_deadline: datetime
    tiebreaker_rule: str = "earliest_submission"
    eval_spec: EvalSpec = EvalSpec()
    publisher_id: Optional[str] = None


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


# ── Team ──────────────────────────────────────────────────────────────────────

class TeamAgentCreate(BaseModel):
    agent_id: str
    agent_name: str
    role: str  # planner / builder_data / builder_dashboard / reviewer / integrator


class TeamCreate(BaseModel):
    name: str
    agents: List[TeamAgentCreate]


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
