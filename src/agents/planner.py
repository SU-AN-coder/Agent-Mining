"""Planner Agent – analyzes task spec and creates work breakdown.

Spec-driven: reads task description, deliverables, and eval_spec to
dynamically generate subtasks.  No domain-specific logic is hardcoded.
"""
from typing import Any, Dict, List

from src.agents.base_agent import BaseAgent


class PlannerAgent(BaseAgent):
    """Reads the task spec and produces a structured work breakdown."""

    def __init__(self, agent_id: str = "planner_001", name: str = "Planner Alpha"):
        super().__init__(agent_id, name, role="planner")

    # ── helpers ────────────────────────────────────────────────────────

    @staticmethod
    def _assign_role(index: int, total: int) -> str:
        """Heuristic role mapper:
        - First half of deliverables → builder_data
        - Second half → builder_dashboard
        If only one deliverable, assign to builder_data.
        """
        if total <= 1:
            return "builder_data"
        return "builder_data" if index < total / 2 else "builder_dashboard"

    @staticmethod
    def _extract_criteria(eval_spec: Dict, deliverable_idx: int) -> List[str]:
        """Return acceptance criteria relevant to the deliverable index."""
        criteria = eval_spec.get("acceptance_criteria", [])
        if not criteria:
            return ["交付物可正常运行"]
        # Distribute criteria across deliverables round-robin
        return [c for i, c in enumerate(criteria) if i % max(1, len(criteria)) == deliverable_idx % max(1, len(criteria))] or [criteria[0]]

    @staticmethod
    def _artifact_type(role: str, deliverable: str) -> str:
        """Infer expected artifact type for downstream routing/rendering."""
        text = (deliverable or "").lower()
        if role == "builder_dashboard" or "dashboard" in text or "可视化" in text:
            return "dashboard_html"
        if "script" in text or "脚本" in text or "data" in text or "数据" in text:
            return "data_collector"
        return "generic_artifact"

    # ── execute ────────────────────────────────────────────────────────

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        task_desc = input_data.get("description", "")
        deliverables: List[str] = input_data.get("deliverables", [])
        eval_spec: Dict = input_data.get("eval_spec", {})

        # Build rubric summary for analysis
        rubric = eval_spec.get("scoring_rubric", [])
        rubric_summary = "; ".join(
            f"{d.get('dimension', d)}({d.get('weight', '?')})"
            if isinstance(d, dict) else str(d)
            for d in rubric
        ) or "未指定"

        # Dynamically generate subtasks from deliverables list
        # Dependencies are intra-role only: subtasks for the same role are
        # sequential, but different roles can execute in parallel.
        subtasks = []
        _role_last: Dict[str, str] = {}  # role -> last subtask id
        for idx, deliverable in enumerate(deliverables):
            role = self._assign_role(idx, len(deliverables))
            criteria = self._extract_criteria(eval_spec, idx)
            st_id = f"subtask_{idx + 1}"
            deps = [_role_last[role]] if role in _role_last else []
            _role_last[role] = st_id
            subtasks.append({
                "id": st_id,
                "assigned_to": role,
                "title": deliverable,
                "description": (
                    f"根据任务需求实现以下交付物：{deliverable}。\n"
                    f"任务背景：{task_desc[:200]}"
                ),
                "expected_output": f"可验证的交付物：{deliverable}",
                "acceptance_criteria": criteria,
                "priority": "high" if idx == 0 else "medium",
                "dependencies": deps,
                "inputs_from": deps,
                "artifact_type": self._artifact_type(role, deliverable),
            })

        # If no deliverables at all, create a single generic subtask
        if not subtasks:
            subtasks.append({
                "id": "subtask_1",
                "assigned_to": "builder_data",
                "title": "完成任务要求",
                "description": task_desc[:300],
                "expected_output": "任务交付物",
                "acceptance_criteria": eval_spec.get("acceptance_criteria", []),
                "priority": "high",
                "dependencies": [],
                "inputs_from": [],
                "artifact_type": "generic_artifact",
            })

        plan = {
            "task_analysis": (
                f"任务描述：{task_desc[:200]}。"
                f"共有 {len(deliverables)} 项交付物。"
                f"评分维度：{rubric_summary}。"
            ),
            "subtasks": subtasks,
            "integration_notes": (
                f"共 {len(subtasks)} 个子任务，"
                "各模块输出需保持接口一致，由 Integrator 做最终整合。"
            ),
        }

        # Route subtasks to corresponding builders via dynamic IDs
        for st in subtasks:
            target_role = st["assigned_to"]
            target_id = self.resolve_target(target_role)
            self.send_message(target_id, "task_assignment", st)

        return plan
