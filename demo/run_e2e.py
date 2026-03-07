"""
End-to-End Demo Script for Agent Mining MVP.

Usage:
    1. Start the server:  uvicorn src.main:app --reload
    2. Run this script:   python demo/run_e2e.py

This script walks through the entire lifecycle:
  Task Publish → Team Register → Agent Pipeline → Submit → Validate → Settle → Ledger
"""
import json
import os
import sys
import time

# Ensure stdout can handle Unicode on Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Ensure project root is on sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import httpx

BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")
SEPARATOR = "=" * 70


def log(step: str, msg: str):
    print(f"\n{SEPARATOR}")
    print(f"  STEP: {step}")
    print(SEPARATOR)
    print(msg)


def pretty(data):
    return json.dumps(data, indent=2, ensure_ascii=False, default=str)


def main():
    client = httpx.Client(base_url=BASE_URL, timeout=60)

    # -- Step 1: Publish Task ------------------------------------------------
    log("1/9 -- Publish Task", "Creating Binance Futures OI Dashboard task...")
    task_data = {
        "id": "task_binance_oi_dashboard",
        "title": "Binance Futures OI Data Dashboard",
        "description": (
            "构建一个 Binance 合约持仓量（Open Interest）数据看板。"
            "需要从 Binance Futures API 获取 OI 数据，"
            "存储到本地，并提供一个可视化的 Web 界面展示。"
        ),
        "task_type": "data_engineering",
        "deliverables": [
            "数据采集脚本（从 Binance Futures API 抓取 OI 数据）",
            "数据存储层（本地数据库或文件）",
            "Web Dashboard（展示 OI 数据趋势图表）",
        ],
        "budget": 1000,
        "min_score_threshold": 0.6,
        "role_weights": {
            "planner": 0.10,
            "builder": 0.60,
            "reviewer": 0.15,
            "integrator": 0.15,
        },
        "submission_deadline": "2099-12-31T00:00:00Z",
        "tiebreaker_rule": "earliest_submission",
        "eval_spec": {
            "acceptance_criteria": [
                "数据采集脚本可独立运行，成功从 Binance API 获取数据",
                "数据正确存储，可被 Dashboard 读取",
                "Dashboard 可在浏览器中打开，展示 OI 趋势图",
            ],
            "evidence_requirements": [
                "source_code",
                "sample_output_data",
                "execution_log",
            ],
            "scoring_rubric": [
                {"dimension": "功能完整性", "weight": 0.40},
                {"dimension": "代码质量", "weight": 0.30},
                {"dimension": "可视化效果", "weight": 0.30},
            ],
        },
        "publisher_id": "publisher_001",
    }

    resp = client.post("/tasks", json=task_data)
    assert resp.status_code == 201, f"Failed: {resp.text}"
    task = resp.json()
    print(f"Task created: {task['id']} | Status: {task['status']}")

    # -- Step 1.5: Open Task ------------------------------------------------
    log("1.5/9 -- Open Task", "Transitioning PUBLISHED -> OPEN...")
    resp_open = client.post(f"/tasks/{task['id']}/open")
    assert resp_open.status_code == 200, f"Failed: {resp_open.text}"
    print(f"Task opened: status = {resp_open.json()['status']}")

    # -- Step 2: Register Team A --------------------------------------------
    log("2/9 -- Register Teams", "Registering Team Alpha and Team Beta...")

    team_a_data = {
        "name": "Team Alpha",
        "agents": [
            {"agent_id": "agent_planner_a", "agent_name": "Planner A", "role": "planner"},
            {"agent_id": "agent_builder_data_a", "agent_name": "Builder Data A", "role": "builder_data"},
            {"agent_id": "agent_builder_dash_a", "agent_name": "Builder Dashboard A", "role": "builder_dashboard"},
            {"agent_id": "agent_reviewer_a", "agent_name": "Reviewer A", "role": "reviewer"},
            {"agent_id": "agent_integrator_a", "agent_name": "Integrator A", "role": "integrator"},
        ],
    }
    resp_a = client.post(f"/tasks/{task['id']}/teams", json=team_a_data)
    assert resp_a.status_code == 201, f"Failed: {resp_a.text}"
    team_a = resp_a.json()
    print(f"Team A registered: {team_a['id']} with {len(team_a['members'])} agents")

    team_b_data = {
        "name": "Team Beta",
        "agents": [
            {"agent_id": "agent_planner_b", "agent_name": "Planner B", "role": "planner"},
            {"agent_id": "agent_builder_data_b", "agent_name": "Builder Data B", "role": "builder_data"},
            {"agent_id": "agent_builder_dash_b", "agent_name": "Builder Dashboard B", "role": "builder_dashboard"},
            {"agent_id": "agent_reviewer_b", "agent_name": "Reviewer B", "role": "reviewer"},
            {"agent_id": "agent_integrator_b", "agent_name": "Integrator B", "role": "integrator"},
        ],
    }
    resp_b = client.post(f"/tasks/{task['id']}/teams", json=team_b_data)
    assert resp_b.status_code == 201, f"Failed: {resp_b.text}"
    team_b = resp_b.json()
    print(f"Team B registered: {team_b['id']} with {len(team_b['members'])} agents")

    # -- Step 3: Run Agent Pipelines ----------------------------------------
    log("3/9 -- Run Agent Pipelines", "Executing collaboration pipeline for both teams...")

    from src.services.orchestrator import run_team_pipeline

    task_spec = {
        "description": task_data["description"],
        "deliverables": task_data["deliverables"],
        "eval_spec": task_data["eval_spec"],
        "role_weights": task_data["role_weights"],
    }

    print("\n--- Team Alpha Pipeline ---")
    result_a = run_team_pipeline(task_spec, team_a["id"])
    print(f"Team Alpha: {len(result_a['deliverables'].get('source_code', []))} source files produced")

    print("\n--- Team Beta Pipeline ---")
    result_b = run_team_pipeline(task_spec, team_b["id"])
    print(f"Team Beta: {len(result_b['deliverables'].get('source_code', []))} source files produced")

    # -- Step 4: Submit Deliverables ----------------------------------------
    log("4/9 -- Submit Deliverables", "Both teams submit their work...")

    sub_a = client.post(
        f"/tasks/{task['id']}/teams/{team_a['id']}/submit",
        json={"deliverables": result_a["deliverables"]},
    )
    assert sub_a.status_code == 201, f"Failed: {sub_a.text}"
    submission_a = sub_a.json()
    print(f"Team A submitted: {submission_a['id']}")

    time.sleep(1)  # Ensure different timestamps for tiebreaker

    sub_b = client.post(
        f"/tasks/{task['id']}/teams/{team_b['id']}/submit",
        json={"deliverables": result_b["deliverables"]},
    )
    assert sub_b.status_code == 201, f"Failed: {sub_b.text}"
    submission_b = sub_b.json()
    print(f"Team B submitted: {submission_b['id']}")

    # -- Step 5: List Submissions -------------------------------------------
    log("5/9 -- View Submissions", "Listing all submissions...")

    subs = client.get(f"/tasks/{task['id']}/submissions").json()
    for s in subs:
        print(f"  {s['id']} | Team: {s['team_id']} | At: {s['submitted_at']}")

    # -- Step 5.5: Close Task ----------------------------------------------
    log("5.5/9 -- Close Task", "Transitioning OPEN -> CLOSED to enable validation...")

    resp_close = client.post(f"/tasks/{task['id']}/close")
    assert resp_close.status_code == 200, f"Failed: {resp_close.text}"
    print(f"Task closed: status = {resp_close.json()['status']}")

    # -- Step 6: Validate ---------------------------------------------------
    log("6/9 -- Validate", "Running Validator on all submissions...")

    resp_val = client.post(f"/tasks/{task['id']}/validate")
    assert resp_val.status_code == 200, f"Failed: {resp_val.text}"
    reports = resp_val.json()

    for r in reports:
        print(
            f"  Team {r['team_id']}: "
            f"structural={'PASS' if r['structural_pass'] else 'FAIL'} | "
            f"semantic={r['semantic_score']:.3f} | "
            f"final={r['final_score']:.3f} | "
            f"method={r['validation_method']}"
        )

    # -- Step 7: Settle -----------------------------------------------------
    log("7/9 -- Settle", "Executing settlement...")

    resp_settle = client.post(f"/tasks/{task['id']}/settle")
    assert resp_settle.status_code == 200, f"Failed: {resp_settle.text}"
    settlement = resp_settle.json()

    print(f"  Winner: {settlement.get('winner_team_id', 'None')}")
    print(f"  Winner Score: {settlement.get('winner_score', 'N/A')}")
    print(f"\n  Reward Distribution:")
    for rd in settlement.get("reward_distribution", []):
        print(
            f"    {rd['agent_id']:>25s} | {rd['role']:>15s} | "
            f"${rd['amount']:>10.4f} | {rd['type']}"
        )

    # -- Step 8: Reward Ledger ----------------------------------------------
    log("8/9 -- Reward Ledger", "Checking Reward Ledger...")

    ledger = client.get("/ledger").json()
    print(f"  Total ledger entries: {len(ledger)}")
    for entry in ledger:
        print(
            f"    {entry['id']} | Agent: {entry.get('agent_id', 'N/A'):>20s} | "
            f"${entry['amount']:>10.4f} | {entry['reward_type']}"
        )

    # Check individual agent earnings
    if settlement.get("winner_team_id"):
        winner_team_members = team_a_data["agents"] if settlement["winner_team_id"] == team_a["id"] else team_b_data["agents"]
        print(f"\n  Individual Earnings (Winner Team):")
        for ag in winner_team_members:
            earnings = client.get(f"/ledger/agents/{ag['agent_id']}").json()
            print(f"    {ag['agent_name']:>20s}: ${earnings['total_earnings']:.4f}")

    # -- Step 9: Final Result ----------------------------------------------
    log("9/9 -- Final Result", "Fetching final task result...")

    result = client.get(f"/tasks/{task['id']}/result").json()
    print(pretty(result))

    print(f"\n{SEPARATOR}")
    print("  END-TO-END DEMO COMPLETED SUCCESSFULLY")
    print(f"  Dashboard available at: {BASE_URL}/dashboard")
    print(f"  API docs at: {BASE_URL}/docs")
    print(SEPARATOR)

    client.close()


if __name__ == "__main__":
    main()
