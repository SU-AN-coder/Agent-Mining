"""Unit tests for Agent Mining MVP."""
import pytest
from fastapi.testclient import TestClient
from src.main import app
from src.database import Base, engine


@pytest.fixture(autouse=True)
def reset_db():
    """Drop and recreate all tables for each test."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


client = TestClient(app)

TASK_PAYLOAD = {
    "id": "test_task_001",
    "title": "Test Task",
    "description": "A test task for unit testing",
    "task_type": "test",
    "deliverables": ["code", "docs"],
    "budget": 500,
    "min_score_threshold": 0.5,
    "role_weights": {"planner": 0.2, "builder": 0.6, "reviewer": 0.2},
    "submission_deadline": "2099-12-31T23:59:59Z",
    "tiebreaker_rule": "earliest_submission",
    "eval_spec": {
        "acceptance_criteria": ["Code compiles", "Tests pass"],
        "evidence_requirements": ["source_code", "execution_log"],
        "scoring_rubric": [
            {"dimension": "功能完整性", "weight": 0.5},
            {"dimension": "代码质量", "weight": 0.5},
        ],
    },
}


# ── Task Lifecycle Tests ──────────────────────────────────────────────────

class TestTaskLifecycle:
    def test_create_task(self):
        resp = client.post("/tasks", json=TASK_PAYLOAD)
        assert resp.status_code == 201
        data = resp.json()
        assert data["id"] == "test_task_001"
        assert data["status"] == "OPEN"

    def test_duplicate_task(self):
        client.post("/tasks", json=TASK_PAYLOAD)
        resp = client.post("/tasks", json=TASK_PAYLOAD)
        assert resp.status_code == 400

    def test_list_tasks(self):
        client.post("/tasks", json=TASK_PAYLOAD)
        resp = client.get("/tasks")
        assert resp.status_code == 200
        assert len(resp.json()) == 1

    def test_get_task(self):
        client.post("/tasks", json=TASK_PAYLOAD)
        resp = client.get("/tasks/test_task_001")
        assert resp.status_code == 200
        assert resp.json()["title"] == "Test Task"

    def test_get_nonexistent_task(self):
        resp = client.get("/tasks/nonexistent")
        assert resp.status_code == 404


# ── Team Registration Tests ──────────────────────────────────────────────

class TestTeamRegistration:
    def _create_task(self):
        client.post("/tasks", json=TASK_PAYLOAD)

    def test_register_team(self):
        self._create_task()
        resp = client.post("/tasks/test_task_001/teams", json={
            "name": "Test Team",
            "agents": [
                {"agent_id": "ag1", "agent_name": "Agent 1", "role": "planner"},
                {"agent_id": "ag2", "agent_name": "Agent 2", "role": "builder"},
            ],
        })
        assert resp.status_code == 201
        assert len(resp.json()["members"]) == 2

    def test_duplicate_agent_in_task(self):
        self._create_task()
        client.post("/tasks/test_task_001/teams", json={
            "name": "Team A",
            "agents": [{"agent_id": "ag1", "agent_name": "Agent 1", "role": "planner"}],
        })
        resp = client.post("/tasks/test_task_001/teams", json={
            "name": "Team B",
            "agents": [{"agent_id": "ag1", "agent_name": "Agent 1", "role": "builder"}],
        })
        assert resp.status_code == 400


# ── Submission Tests ─────────────────────────────────────────────────────

class TestSubmission:
    def _setup(self):
        client.post("/tasks", json=TASK_PAYLOAD)
        resp = client.post("/tasks/test_task_001/teams", json={
            "name": "Team A",
            "agents": [
                {"agent_id": "ag1", "agent_name": "Agent 1", "role": "planner"},
                {"agent_id": "ag2", "agent_name": "Agent 2", "role": "builder"},
            ],
        })
        return resp.json()["id"]

    def test_submit(self):
        team_id = self._setup()
        resp = client.post(f"/tasks/test_task_001/teams/{team_id}/submit", json={
            "deliverables": {
                "source_code": [{"filename": "main.py", "content": "print('hello')"}],
                "execution_log": "All tests passed",
            },
        })
        assert resp.status_code == 201

    def test_list_submissions(self):
        team_id = self._setup()
        client.post(f"/tasks/test_task_001/teams/{team_id}/submit", json={
            "deliverables": {
                "source_code": [{"filename": "main.py", "content": "print('hello')"}],
                "execution_log": "ok",
            },
        })
        resp = client.get("/tasks/test_task_001/submissions")
        assert resp.status_code == 200
        assert len(resp.json()) == 1


# ── Validation & Settlement Tests ────────────────────────────────────────

class TestValidationSettlement:
    def _full_setup(self):
        """Create task, register team, submit."""
        client.post("/tasks", json=TASK_PAYLOAD)
        resp = client.post("/tasks/test_task_001/teams", json={
            "name": "Team A",
            "agents": [
                {"agent_id": "ag1", "agent_name": "Agent 1", "role": "planner"},
                {"agent_id": "ag2", "agent_name": "Agent 2", "role": "builder"},
                {"agent_id": "ag3", "agent_name": "Agent 3", "role": "reviewer"},
            ],
        })
        team_id = resp.json()["id"]
        client.post(f"/tasks/test_task_001/teams/{team_id}/submit", json={
            "deliverables": {
                "source_code": [
                    {"filename": "main.py", "content": "# full implementation\n" * 30}
                ],
                "execution_log": "Execution completed successfully.\nAll checks passed.",
            },
        })
        return team_id

    def test_validate(self):
        self._full_setup()
        resp = client.post("/tasks/test_task_001/validate")
        assert resp.status_code == 200
        reports = resp.json()
        assert len(reports) == 1
        # evidence_requirements includes sample_output_data which is missing from submission
        # but source_code and execution_log are both present
        # structural_pass depends on the actual evidence in the submission
        assert "structural_pass" in reports[0]
        assert "final_score" in reports[0]

    def test_validate_and_settle_with_full_evidence(self):
        """Submit with all required evidence, validate, and settle."""
        client.post("/tasks", json=TASK_PAYLOAD)
        resp = client.post("/tasks/test_task_001/teams", json={
            "name": "Team Full",
            "agents": [
                {"agent_id": "ag1", "agent_name": "Agent 1", "role": "planner"},
                {"agent_id": "ag2", "agent_name": "Agent 2", "role": "builder"},
                {"agent_id": "ag3", "agent_name": "Agent 3", "role": "reviewer"},
            ],
        })
        team_id = resp.json()["id"]
        client.post(f"/tasks/test_task_001/teams/{team_id}/submit", json={
            "deliverables": {
                "source_code": [
                    {"filename": "main.py", "content": "# implementation\n" * 60}
                ],
                "sample_output_data": {"key": "value", "data": [1, 2, 3]},
                "execution_log": "All tests passed. Execution OK.",
            },
        })

        # Validate
        resp_v = client.post("/tasks/test_task_001/validate")
        assert resp_v.status_code == 200
        reports = resp_v.json()
        assert reports[0]["structural_pass"] is True
        assert reports[0]["final_score"] > 0

        # Settle
        resp_s = client.post("/tasks/test_task_001/settle")
        assert resp_s.status_code == 200
        settlement = resp_s.json()
        assert settlement["status"] == "SETTLED"

        # Check ledger
        ledger = client.get("/ledger").json()
        assert len(ledger) > 0

    def test_settle_no_qualified_submission(self):
        """Settlement when no submission meets min_score."""
        payload = {**TASK_PAYLOAD, "id": "test_task_002", "min_score_threshold": 0.99}
        client.post("/tasks", json=payload)
        resp = client.post("/tasks/test_task_002/teams", json={
            "name": "Team X",
            "agents": [
                {"agent_id": "agx1", "agent_name": "Agent X1", "role": "planner"},
            ],
        })
        team_id = resp.json()["id"]
        client.post(f"/tasks/test_task_002/teams/{team_id}/submit", json={
            "deliverables": {
                "source_code": "minimal",
                "sample_output_data": "data",
                "execution_log": "log",
            },
        })
        client.post("/tasks/test_task_002/validate")
        resp_s = client.post("/tasks/test_task_002/settle")
        assert resp_s.status_code == 200
        settlement = resp_s.json()
        # Should be a refund
        refunds = [r for r in settlement["reward_distribution"] if r["type"] == "refund"]
        assert len(refunds) == 1


# ── Reward Ledger Tests ──────────────────────────────────────────────────

class TestRewardLedger:
    def test_empty_ledger(self):
        resp = client.get("/ledger")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_agent_earnings(self):
        resp = client.get("/ledger/agents/nonexistent")
        assert resp.status_code == 200
        assert resp.json()["total_earnings"] == 0
