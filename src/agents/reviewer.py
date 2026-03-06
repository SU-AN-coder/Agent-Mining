"""Reviewer Agent – checks quality of builder outputs."""
from datetime import datetime
from typing import Any, Dict, List

from src.agents.base_agent import BaseAgent


class ReviewerAgent(BaseAgent):
    """Reviews all builder outputs against acceptance criteria."""

    def __init__(self, agent_id: str = "reviewer_001", name: str = "Reviewer Alpha"):
        super().__init__(agent_id, name, role="reviewer")

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        input_data should contain:
          - builder_outputs: list of builder output dicts
          - eval_spec: the task's eval_spec
        """
        builder_outputs = input_data.get("builder_outputs", [])
        eval_spec = input_data.get("eval_spec", {})
        criteria = eval_spec.get("acceptance_criteria", [])
        rubric = eval_spec.get("scoring_rubric", [])

        # Check acceptance criteria
        criteria_checks = []
        for criterion in criteria:
            passed, comment = self._check_criterion(criterion, builder_outputs)
            criteria_checks.append({
                "criterion": criterion,
                "passed": passed,
                "comment": comment,
            })

        # Score dimensions
        dimension_scores = []
        for dim in rubric:
            score = self._score_dimension(dim["dimension"], builder_outputs)
            dimension_scores.append({
                "dimension": dim["dimension"],
                "score": score,
                "comment": f"Heuristic review score for {dim['dimension']}",
            })

        all_passed = all(c["passed"] for c in criteria_checks)
        issues = []
        if not all_passed:
            issues.append({
                "severity": "major",
                "description": "Some acceptance criteria not met",
                "suggestion": "Review failed criteria and improve deliverables",
            })

        result = {
            "overall_assessment": (
                "All acceptance criteria met. Deliverables look good."
                if all_passed
                else "Some acceptance criteria failed. See details."
            ),
            "criteria_checks": criteria_checks,
            "dimension_scores": dimension_scores,
            "issues": issues,
            "approved": all_passed,
            "reviewed_at": datetime.utcnow().isoformat(),
        }

        self.send_message("integrator_001", "review_report", result)
        return result

    def _check_criterion(self, criterion: str, outputs: List[Dict]) -> tuple:
        """Simple heuristic check for a criterion."""
        crit_lower = criterion.lower()
        all_content = str(outputs).lower()

        if "数据采集" in crit_lower or "脚本" in crit_lower:
            has_script = "oi_collector" in all_content or "collector" in all_content
            return has_script, "Data collection script found" if has_script else "No data collection script"

        if "存储" in crit_lower or "数据" in crit_lower:
            has_data = "sample_output_data" in all_content or "json" in all_content
            return has_data, "Data storage evidence found" if has_data else "No data storage evidence"

        if "dashboard" in crit_lower or "浏览器" in crit_lower or "可视化" in crit_lower:
            has_html = "html" in all_content or "dashboard" in all_content
            return has_html, "Dashboard HTML found" if has_html else "No dashboard found"

        # Default: pass if any content exists
        return len(outputs) > 0, "Content exists"

    def _score_dimension(self, dimension: str, outputs: List[Dict]) -> float:
        """Simple heuristic scoring."""
        all_content = str(outputs).lower()
        dim_lower = dimension.lower()

        if "完整" in dim_lower or "功能" in dim_lower:
            score = 0.5
            if "oi_collector" in all_content:
                score += 0.15
            if "dashboard" in all_content:
                score += 0.15
            if "sample_output_data" in all_content:
                score += 0.10
            return min(score, 1.0)

        if "代码" in dim_lower or "质量" in dim_lower:
            return 0.75  # Simulated

        if "可视化" in dim_lower or "效果" in dim_lower:
            if "chart" in all_content:
                return 0.80
            return 0.50

        return 0.60
