"""Orchestrator – runs the full Agent collaboration pipeline for a team."""
import logging
from typing import Any, Dict

from src.agents.planner import PlannerAgent
from src.agents.builder_data import BuilderDataAgent
from src.agents.builder_dashboard import BuilderDashboardAgent
from src.agents.reviewer import ReviewerAgent
from src.agents.integrator import IntegratorAgent

logger = logging.getLogger(__name__)


def run_team_pipeline(task_spec: Dict[str, Any], team_id: str) -> Dict[str, Any]:
    """
    Execute the full collaboration pipeline:
    Planner → [Builder_Data + Builder_Dashboard] → Reviewer → Integrator → Deliverables

    Args:
        task_spec: full task specification dict
        team_id: team identifier (used to namespace agent IDs)

    Returns:
        Final deliverables dict ready for submission
    """
    prefix = team_id.replace("team_", "")

    logger.info(f"[{team_id}] Starting pipeline")

    # Step 1: Planner
    planner = PlannerAgent(agent_id=f"planner_{prefix}", name=f"Planner ({team_id})")
    plan = planner.execute(task_spec)
    logger.info(f"[{team_id}] Planner produced {len(plan.get('subtasks', []))} subtasks")

    # Step 2: Builders (in MVP, sequential but logically parallel)
    builder_data = BuilderDataAgent(
        agent_id=f"builder_data_{prefix}", name=f"BuilderData ({team_id})"
    )
    data_output = builder_data.execute(plan.get("subtasks", [{}])[0])
    logger.info(f"[{team_id}] BuilderData completed")

    builder_dash = BuilderDashboardAgent(
        agent_id=f"builder_dashboard_{prefix}", name=f"BuilderDashboard ({team_id})"
    )
    dash_output = builder_dash.execute(plan.get("subtasks", [{}])[-1])
    logger.info(f"[{team_id}] BuilderDashboard completed")

    # Step 3: Reviewer
    reviewer = ReviewerAgent(
        agent_id=f"reviewer_{prefix}", name=f"Reviewer ({team_id})"
    )
    review_report = reviewer.execute({
        "builder_outputs": [data_output, dash_output],
        "eval_spec": task_spec.get("eval_spec", {}),
    })
    logger.info(f"[{team_id}] Reviewer: approved={review_report.get('approved')}")

    # Step 4: Integrator
    integrator = IntegratorAgent(
        agent_id=f"integrator_{prefix}", name=f"Integrator ({team_id})"
    )
    final = integrator.execute({
        "builder_outputs": [data_output, dash_output],
        "review_report": review_report,
    })
    logger.info(f"[{team_id}] Integration completed")

    # Collect all inter-agent messages
    all_messages = (
        planner.messages
        + builder_data.messages
        + builder_dash.messages
        + reviewer.messages
        + integrator.messages
    )

    return {
        "deliverables": final["deliverables"],
        "pipeline_log": {
            "plan": plan,
            "review_report": review_report,
            "integration_report": final.get("integration_report", ""),
            "run_instructions": final.get("run_instructions", ""),
            "messages": all_messages,
        },
    }
