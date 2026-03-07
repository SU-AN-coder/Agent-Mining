"""Reviewer Agent – checks quality of builder outputs.

Spec-driven: evaluates builder outputs against the eval_spec's
acceptance_criteria and scoring_rubric generically, without
domain-specific keyword matching.
"""
from typing import Any, Dict, List, Tuple

from src.agents.base_agent import BaseAgent
from src.config import utcnow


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
            dim_name = dim["dimension"] if isinstance(dim, dict) else str(dim)
            score = self._score_dimension(dim_name, builder_outputs)
            dimension_scores.append({
                "dimension": dim_name,
                "score": score,
                "comment": f"Heuristic review score for {dim_name}",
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
            "reviewed_at": utcnow().isoformat(),
        }

        # Dynamic routing via team context
        integrator_id = self.resolve_target("integrator")
        self.send_message(integrator_id, "review_report", result)
        return result

    # ── Generic criterion checking ────────────────────────────────────

    def _check_criterion(
        self, criterion: str, outputs: List[Dict]
    ) -> Tuple[bool, str]:
        """Generic heuristic: check whether the builder outputs contain
        evidence that the criterion may be satisfied.

        Strategy:
        1. Flatten all output content into a single text blob
        2. Check that source files, data, and logs exist
        3. Look for keyword overlap between criterion text and the content
        """
        all_content = str(outputs).lower()
        crit_words = set(criterion.lower().replace("，", " ").replace("、", " ").split())
        # Remove very common stop-words
        crit_words -= {"的", "是", "在", "和", "了", "有", "被", "能", "可", "要",
                       "a", "the", "is", "in", "and", "or", "to", "for", "can", "be"}

        # Evidence signals
        has_code = "source_files" in all_content or "filename" in all_content
        has_data = "sample_output_data" in all_content or "data" in all_content
        has_log = "execution_log" in all_content or "log" in all_content

        # Keyword overlap: what fraction of criterion words appear in content?
        if crit_words:
            overlap = sum(1 for w in crit_words if w in all_content) / len(crit_words)
        else:
            overlap = 1.0

        passed = (has_code or has_data or has_log) and overlap >= 0.3

        if passed:
            return True, f"Evidence found (overlap={overlap:.0%}, code={has_code}, data={has_data}, log={has_log})"
        return False, f"Insufficient evidence (overlap={overlap:.0%})"

    def _score_dimension(self, dimension: str, outputs: List[Dict]) -> float:
        """Generic heuristic scoring based on output richness."""
        all_content = str(outputs).lower()

        # Base score from content volume
        content_len = len(all_content)
        if content_len > 5000:
            base = 0.70
        elif content_len > 2000:
            base = 0.60
        elif content_len > 500:
            base = 0.50
        else:
            base = 0.30

        # Bonuses for different evidence types
        bonus = 0.0
        if "source_files" in all_content:
            bonus += 0.10
        if "sample_output_data" in all_content:
            bonus += 0.05
        if "execution_log" in all_content:
            bonus += 0.05
        if "html" in all_content or "chart" in all_content:
            bonus += 0.05

        return min(base + bonus, 1.0)
