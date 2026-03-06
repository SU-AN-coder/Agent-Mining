"""Semantic Validator – LLM-driven quality scoring with rule-engine fallback."""
import json
import logging
from typing import Any, Dict

from src.config import OPENAI_API_KEY, OPENAI_BASE_URL, OPENAI_MODEL
from src.models.task import Task
from src.models.submission import Submission

logger = logging.getLogger(__name__)

VALIDATOR_SYSTEM_PROMPT = """你是 Agent Mining 系统的评审专家（Validator）。你的任务是根据给定的评分标准，对一份交付物进行客观、专业的质量评分。

评分规则：
1. 你将收到：
   - 任务描述（task description）
   - 验收标准（acceptance_criteria）
   - 评分维度和权重（scoring_rubric）
   - 交付物内容摘要（deliverables summary）

2. 你需要：
   - 按照 scoring_rubric 中的每个维度独立评分
   - 每个维度的分数范围是 0.0 到 1.0
   - 为每个评分提供简短的理由

3. 评分标准：
   - 0.0 ~ 0.3：严重不足，基本没有满足要求
   - 0.3 ~ 0.5：部分完成，有明显缺陷
   - 0.5 ~ 0.7：基本完成，有改进空间
   - 0.7 ~ 0.9：良好完成，质量较高
   - 0.9 ~ 1.0：优秀，超出预期

4. 输出格式（严格 JSON，不要有任何其他文字）：
{
  "dimension_scores": [
    {
      "dimension": "维度名称",
      "weight": 0.4,
      "score": 0.85,
      "reason": "评分理由"
    }
  ],
  "overall_comment": "整体评价",
  "weighted_score": 0.82
}

注意：
- 保持客观公正
- 如果交付物明显不完整或质量极差，不要给高分
- 重点关注功能是否真正可用，而非仅仅是否存在代码
"""


class SemanticValidator:
    """
    LLM-based semantic scoring with automatic fallback to rule engine.
    """

    def validate(self, task: Task, submission: Submission) -> Dict[str, Any]:
        """Validate a submission semantically. Try LLM first, fallback to rules."""
        if OPENAI_API_KEY:
            try:
                return self._validate_with_llm(task, submission)
            except Exception as e:
                logger.warning(f"LLM validation failed, falling back to rules: {e}")
        return self._validate_with_rules(task, submission)

    # ── LLM path ──────────────────────────────────────────────────────────────

    def _validate_with_llm(self, task: Task, submission: Submission) -> Dict[str, Any]:
        from openai import OpenAI

        client = OpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_BASE_URL)

        eval_spec = task.eval_spec or {}
        deliverables = submission.deliverables or {}

        # Build a concise summary of deliverables (truncate large content)
        deliverables_summary = self._summarise_deliverables(deliverables)

        user_msg = (
            f"## 任务描述\n{task.description}\n\n"
            f"## 验收标准\n"
            + "\n".join(f"- {c}" for c in eval_spec.get("acceptance_criteria", []))
            + f"\n\n## 评分维度\n"
            + "\n".join(
                f"- {d['dimension']}（权重 {d['weight']}）"
                for d in eval_spec.get("scoring_rubric", [])
            )
            + f"\n\n## 交付物摘要\n{deliverables_summary}"
        )

        response = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {"role": "system", "content": VALIDATOR_SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            temperature=0.3,
            response_format={"type": "json_object"},
        )

        raw = response.choices[0].message.content
        result = json.loads(raw)
        result["method"] = "llm"
        result["model"] = OPENAI_MODEL

        # Recompute weighted_score to be safe
        ws = 0.0
        for ds in result.get("dimension_scores", []):
            ws += ds["score"] * ds["weight"]
        result["weighted_score"] = round(ws, 4)

        return result

    # ── Rule-engine fallback ──────────────────────────────────────────────────

    def _validate_with_rules(self, task: Task, submission: Submission) -> Dict[str, Any]:
        eval_spec = task.eval_spec or {}
        deliverables = submission.deliverables or {}
        rubric = eval_spec.get("scoring_rubric", [])

        dimension_scores = []
        for dim in rubric:
            name = dim["dimension"]
            weight = dim["weight"]
            score = self._rule_score(name, deliverables, eval_spec)
            dimension_scores.append({
                "dimension": name,
                "weight": weight,
                "score": score,
                "reason": f"Rule-engine score based on heuristics",
            })

        ws = sum(d["score"] * d["weight"] for d in dimension_scores)
        return {
            "dimension_scores": dimension_scores,
            "overall_comment": "Scored by rule engine (LLM unavailable)",
            "weighted_score": round(ws, 4),
            "method": "rule_engine",
        }

    def _rule_score(self, dimension: str, deliverables: dict, eval_spec: dict) -> float:
        """Heuristic scoring per dimension."""
        dim_lower = dimension.lower()

        if "完整" in dim_lower or "功能" in dim_lower:
            # Functional completeness: check how many evidence types are present
            required = eval_spec.get("evidence_requirements", [])
            present = sum(1 for r in required if r in deliverables and deliverables[r])
            return round(present / max(len(required), 1), 2)

        if "代码" in dim_lower or "质量" in dim_lower:
            # Code quality: heuristic based on source code length
            src = deliverables.get("source_code", "")
            if isinstance(src, list):
                total_lines = sum(
                    len(str(f.get("content", "")).split("\n"))
                    for f in src
                    if isinstance(f, dict)
                )
            else:
                total_lines = len(str(src).split("\n"))
            if total_lines > 100:
                return 0.75
            if total_lines > 50:
                return 0.55
            if total_lines > 10:
                return 0.40
            return 0.25

        if "可视化" in dim_lower or "效果" in dim_lower:
            # Visualization: check for HTML / chart references
            src = deliverables.get("source_code", "")
            text = json.dumps(src) if not isinstance(src, str) else src
            has_html = "html" in text.lower() or "<html" in text.lower()
            has_chart = "chart" in text.lower() or "echarts" in text.lower()
            if has_html and has_chart:
                return 0.75
            if has_html:
                return 0.55
            return 0.30

        # Default
        return 0.50

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _summarise_deliverables(deliverables: dict, max_len: int = 3000) -> str:
        """Create a truncated text summary of deliverables for LLM context."""
        parts = []
        for key, val in deliverables.items():
            val_str = json.dumps(val, ensure_ascii=False) if not isinstance(val, str) else val
            if len(val_str) > max_len:
                val_str = val_str[:max_len] + "... [truncated]"
            parts.append(f"### {key}\n{val_str}")
        return "\n\n".join(parts)
