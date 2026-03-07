"""Unit tests for Agent Mining MVP."""
import pytest
from fastapi.testclient import TestClient
from src.main import app
from src.database import Base, engine
from src.services.orchestrator import run_team_pipeline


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
        assert data["status"] == "PUBLISHED"

    def test_open_task(self):
        client.post("/tasks", json=TASK_PAYLOAD)
        resp = client.post("/tasks/test_task_001/open")
        assert resp.status_code == 200
        assert resp.json()["status"] == "OPEN"

    def test_cannot_open_already_open_task(self):
        client.post("/tasks", json=TASK_PAYLOAD)
        client.post("/tasks/test_task_001/open")
        resp = client.post("/tasks/test_task_001/open")
        assert resp.status_code == 400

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

    def test_close_task(self):
        client.post("/tasks", json=TASK_PAYLOAD)
        client.post("/tasks/test_task_001/open")
        resp = client.post("/tasks/test_task_001/close")
        assert resp.status_code == 200
        assert resp.json()["status"] == "CLOSED"

    def test_cannot_validate_open_task(self):
        """Spec: only CLOSED tasks can be validated (no auto OPEN→CLOSED)."""
        client.post("/tasks", json=TASK_PAYLOAD)
        client.post("/tasks/test_task_001/open")
        resp = client.post("/tasks/test_task_001/teams", json={
            "name": "T", "agents": [{"agent_id": "a1", "agent_name": "A1", "role": "planner"}],
        })
        team_id = resp.json()["id"]
        client.post(f"/tasks/test_task_001/teams/{team_id}/submit", json={
            "deliverables": {"source_code": "x", "execution_log": "y"},
        })
        resp = client.post("/tasks/test_task_001/validate")
        assert resp.status_code == 400  # Must be CLOSED first


# ── Validation Constraint Tests ───────────────────────────────────────────

class TestValidationConstraints:
    def test_role_weights_must_sum_to_one(self):
        bad = {**TASK_PAYLOAD, "id": "bad_rw", "role_weights": {"a": 0.5, "b": 0.3}}
        resp = client.post("/tasks", json=bad)
        assert resp.status_code == 422  # Pydantic validation error

    def test_scoring_rubric_must_sum_to_one(self):
        bad = {**TASK_PAYLOAD, "id": "bad_sr", "eval_spec": {
            "scoring_rubric": [{"dimension": "x", "weight": 0.3}, {"dimension": "y", "weight": 0.3}],
        }}
        resp = client.post("/tasks", json=bad)
        assert resp.status_code == 422

    def test_contribution_split_must_sum_to_one(self):
        client.post("/tasks", json=TASK_PAYLOAD)
        client.post("/tasks/test_task_001/open")
        resp = client.post("/tasks/test_task_001/teams", json={
            "name": "T", "agents": [
                {"agent_id": "a1", "agent_name": "A1", "role": "planner"},
                {"agent_id": "a2", "agent_name": "A2", "role": "builder"},
            ],
        })
        team_id = resp.json()["id"]
        resp = client.post(f"/tasks/test_task_001/teams/{team_id}/submit", json={
            "deliverables": {"source_code": "x"},
            "contribution_split": {"a1": 0.3, "a2": 0.3},  # sum=0.6, not 1.0
        })
        assert resp.status_code == 422

    def test_contribution_split_nonmember_rejected(self):
        client.post("/tasks", json=TASK_PAYLOAD)
        client.post("/tasks/test_task_001/open")
        resp = client.post("/tasks/test_task_001/teams", json={
            "name": "T", "agents": [{"agent_id": "a1", "agent_name": "A1", "role": "planner"}],
        })
        team_id = resp.json()["id"]
        resp = client.post(f"/tasks/test_task_001/teams/{team_id}/submit", json={
            "deliverables": {"source_code": "x"},
            "contribution_split": {"a1": 0.5, "outsider": 0.5},
        })
        assert resp.status_code == 400  # Service layer ValueError

    def test_submission_deadline_enforced_at_submit(self):
        past_deadline_payload = {
            **TASK_PAYLOAD,
            "id": "task_deadline_past_001",
            "submission_deadline": "2000-01-01T00:00:00Z",
        }
        client.post("/tasks", json=past_deadline_payload)
        client.post("/tasks/task_deadline_past_001/open")

        resp = client.post("/tasks/task_deadline_past_001/teams", json={
            "name": "Late Team",
            "agents": [{"agent_id": "late1", "agent_name": "Late 1", "role": "planner"}],
        })
        team_id = resp.json()["id"]

        submit = client.post(f"/tasks/task_deadline_past_001/teams/{team_id}/submit", json={
            "deliverables": {"source_code": "x", "execution_log": "y"},
        })
        assert submit.status_code == 400


# ── Team Registration Tests ──────────────────────────────────────────────

class TestTeamRegistration:
    def _create_task(self):
        client.post("/tasks", json=TASK_PAYLOAD)
        client.post("/tasks/test_task_001/open")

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
        client.post("/tasks/test_task_001/open")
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
        """Create task, register team, submit, then close."""
        client.post("/tasks", json=TASK_PAYLOAD)
        client.post("/tasks/test_task_001/open")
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
        # Close the task before validation (lifecycle fix)
        client.post("/tasks/test_task_001/close")
        return team_id

    def test_validate(self):
        self._full_setup()
        resp = client.post("/tasks/test_task_001/validate")
        assert resp.status_code == 200
        reports = resp.json()
        assert len(reports) == 1
        assert "structural_pass" in reports[0]
        assert "final_score" in reports[0]

    def test_validate_and_settle_with_full_evidence(self):
        """Submit with all required evidence, validate, and settle."""
        client.post("/tasks", json=TASK_PAYLOAD)
        client.post("/tasks/test_task_001/open")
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

        # Close first, then validate
        client.post("/tasks/test_task_001/close")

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

        # Verify economic distribution does not exceed team pool
        team_rewards = [r for r in settlement["reward_distribution"] if r["type"] == "team_reward"]
        total_team = sum(r["amount"] for r in team_rewards)
        budget = TASK_PAYLOAD["budget"]
        winner_score = settlement["winner_score"]
        expected_pool = budget * 0.88 * winner_score
        assert total_team <= expected_pool + 0.01, (
            f"Team rewards {total_team} exceed pool {expected_pool}"
        )

    def test_settle_no_qualified_submission(self):
        """Settlement when no submission meets min_score."""
        payload = {**TASK_PAYLOAD, "id": "test_task_002", "min_score_threshold": 0.99}
        client.post("/tasks", json=payload)
        client.post("/tasks/test_task_002/open")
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
        # Close, then validate
        client.post("/tasks/test_task_002/close")
        client.post("/tasks/test_task_002/validate")
        resp_s = client.post("/tasks/test_task_002/settle")
        assert resp_s.status_code == 200
        settlement = resp_s.json()
        # Should be a refund
        refunds = [r for r in settlement["reward_distribution"] if r["type"] == "refund"]
        assert len(refunds) == 1

    def test_reviewer_score_is_server_recomputed(self):
        client.post("/tasks", json={**TASK_PAYLOAD, "id": "task_review_spoof_001"})
        client.post("/tasks/task_review_spoof_001/open")

        resp = client.post("/tasks/task_review_spoof_001/teams", json={
            "name": "Spoof Team",
            "agents": [
                {"agent_id": "s1", "agent_name": "S1", "role": "planner"},
                {"agent_id": "s2", "agent_name": "S2", "role": "builder"},
            ],
        })
        team_id = resp.json()["id"]

        # Attempt to spoof reviewer report with perfect score.
        client.post(f"/tasks/task_review_spoof_001/teams/{team_id}/submit", json={
            "deliverables": {
                "source_code": [{"filename": "x.py", "content": "print('x')"}],
                "sample_output_data": {"ok": True},
                "execution_log": "ok",
                "reviewer_report": {
                    "approved": True,
                    "dimension_scores": [
                        {"dimension": "功能完整性", "score": 1.0},
                        {"dimension": "代码质量", "score": 1.0},
                    ],
                },
            },
        })

        client.post("/tasks/task_review_spoof_001/close")
        validate = client.post("/tasks/task_review_spoof_001/validate")
        assert validate.status_code == 200
        report = validate.json()[0]
        assert report["semantic_details"].get("reviewer_source") == "server_recomputed"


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


# ── Orchestration & Task Dashboard Tests ───────────────────────────────

class TestExecutionAndTaskDashboard:
    def test_orchestrator_executes_all_subtasks(self):
        task_spec = {
            "id": "task_multi_001",
            "title": "Multi deliverable task",
            "description": "Create data layer and dashboard with multiple deliverables.",
            "deliverables": ["data script", "data storage", "dashboard UI", "integration docs"],
            "eval_spec": {
                "acceptance_criteria": ["A", "B", "C", "D"],
                "scoring_rubric": [{"dimension": "功能完整性", "weight": 1.0}],
            },
        }

        result = run_team_pipeline(task_spec, "team_testmulti")
        order = result["pipeline_log"].get("subtask_execution_order", [])
        assert len(order) == 4

    def test_task_scoped_dashboard_route(self):
        payload = {**TASK_PAYLOAD, "id": "test_task_dashboard_001"}
        client.post("/tasks", json=payload)
        client.post("/tasks/test_task_dashboard_001/open")

        team_resp = client.post("/tasks/test_task_dashboard_001/teams", json={
            "name": "Dash Team",
            "agents": [
                {"agent_id": "d1", "agent_name": "D1", "role": "planner"},
            ],
        })
        team_id = team_resp.json()["id"]

        html = "<html><body><h1>Custom Task Dashboard</h1></body></html>"
        submit_resp = client.post(
            f"/tasks/test_task_dashboard_001/teams/{team_id}/submit",
            json={
                "deliverables": {
                    "dashboard_html": html,
                    "source_code": [],
                    "execution_log": "ok",
                }
            },
        )
        assert submit_resp.status_code == 201

        resp = client.get("/tasks/test_task_dashboard_001/dashboard")
        assert resp.status_code == 200
        assert "Custom Task Dashboard" in resp.text
