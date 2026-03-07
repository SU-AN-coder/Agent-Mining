"""Orchestrator – runs the full Agent collaboration pipeline for a team."""
import logging
from typing import Any, Dict, List

from src.agents.planner import PlannerAgent
from src.agents.builder_data import BuilderDataAgent
from src.agents.builder_dashboard import BuilderDashboardAgent
from src.agents.reviewer import ReviewerAgent
from src.agents.integrator import IntegratorAgent

logger = logging.getLogger(__name__)


def _run_subtasks(
    subtasks: List[Dict[str, Any]],
    task_spec: Dict[str, Any],
    agents: Dict[str, Any],
) -> Dict[str, Any]:
    """Execute all subtasks in dependency order.

    This avoids the old behavior where only the first and last subtasks were
    executed. If dependencies cannot be resolved, it raises an error.
    """
    pending = [dict(st) for st in subtasks]
    completed = set()
    subtask_outputs: Dict[str, Dict[str, Any]] = {}
    builder_outputs: List[Dict[str, Any]] = []
    execution_order: List[str] = []

    while pending:
        progressed = False

        for st in list(pending):
            st_id = st.get("id", "")
            deps = set(st.get("dependencies", []))
            if not deps.issubset(completed):
                continue

            role = st.get("assigned_to")
            if role not in agents:
                raise ValueError(f"Unsupported subtask role: {role}")

            # Consume planner assignment message as the primary task handoff.
            assignment_msg = agents[role].take_message(
                message_type="task_assignment",
                predicate=lambda m: (m.get("payload") or {}).get("id") == st_id,
            )
            assignment_payload = assignment_msg.get("payload", {}) if assignment_msg else {}

            payload = {
                **st,
                **assignment_payload,
                "task_id": task_spec.get("id"),
                "task_title": task_spec.get("title"),
                "task_description": task_spec.get("description"),
                "eval_spec": task_spec.get("eval_spec", {}),
                "completed_subtask_ids": sorted(completed),
                "upstream_outputs": {
                    dep_id: subtask_outputs.get(dep_id) for dep_id in st.get("dependencies", [])
                },
            }

            output = agents[role].execute(payload)
            subtask_outputs[st_id] = output
            builder_outputs.append(output)
            execution_order.append(st_id)
            completed.add(st_id)
            pending.remove(st)
            progressed = True

        if not progressed:
            unresolved = [st.get("id") for st in pending]
            raise ValueError(
                f"Cannot resolve subtask dependencies. Remaining subtasks: {unresolved}"
            )

    return {
        "builder_outputs": builder_outputs,
        "subtask_outputs": subtask_outputs,
        "execution_order": execution_order,
    }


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

    # Build team context: role → actual agent_id
    team_context: Dict[str, str] = {
        "planner": f"planner_{prefix}",
        "builder_data": f"builder_data_{prefix}",
        "builder_dashboard": f"builder_dashboard_{prefix}",
        "reviewer": f"reviewer_{prefix}",
        "integrator": f"integrator_{prefix}",
    }

    planner = PlannerAgent(agent_id=team_context["planner"], name=f"Planner ({team_id})")
    builder_data = BuilderDataAgent(
        agent_id=team_context["builder_data"], name=f"BuilderData ({team_id})"
    )
    builder_dash = BuilderDashboardAgent(
        agent_id=team_context["builder_dashboard"], name=f"BuilderDashboard ({team_id})"
    )
    reviewer = ReviewerAgent(
        agent_id=team_context["reviewer"], name=f"Reviewer ({team_id})"
    )
    integrator = IntegratorAgent(
        agent_id=team_context["integrator"], name=f"Integrator ({team_id})"
    )

    agents = {
        "planner": planner,
        "builder_data": builder_data,
        "builder_dashboard": builder_dash,
        "reviewer": reviewer,
        "integrator": integrator,
    }

    # Build fast recipient lookup and wire message dispatcher.
    id_to_agent = {ag.agent_id: ag for ag in agents.values()}

    def dispatch_message(msg: Dict[str, Any]):
        target = id_to_agent.get(msg.get("to_agent"))
        if target:
            target.receive_message(msg)

    for ag in agents.values():
        ag.set_team_context(team_context)
        ag.set_message_dispatcher(dispatch_message)

    # Step 1: Planner
    plan = planner.execute(task_spec)
    subtasks = plan.get("subtasks", [])
    logger.info(f"[{team_id}] Planner produced {len(subtasks)} subtasks")

    # Step 2: Execute all subtasks (not only first/last)
    subtask_result = _run_subtasks(subtasks, task_spec, agents)
    builder_outputs = subtask_result["builder_outputs"]
    logger.info(
        f"[{team_id}] Executed {len(subtask_result['execution_order'])} subtasks"
    )

    # Step 3: Reviewer
    review_report = reviewer.execute({
        "builder_outputs": builder_outputs,
        "eval_spec": task_spec.get("eval_spec", {}),
    })
    logger.info(f"[{team_id}] Reviewer: approved={review_report.get('approved')}")

    # Step 4: Integrator
    final = integrator.execute({
        "builder_outputs": builder_outputs,
        "plan": plan,
        "subtask_outputs": subtask_result["subtask_outputs"],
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
            "subtask_execution_order": subtask_result["execution_order"],
            "review_report": review_report,
            "integration_report": final.get("integration_report", ""),
            "run_instructions": final.get("run_instructions", ""),
            "messages": all_messages,
        },
    }
