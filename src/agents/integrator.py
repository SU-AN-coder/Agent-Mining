"""Integrator Agent – combines all outputs into final submission."""
from datetime import datetime
from typing import Any, Dict, List

from src.agents.base_agent import BaseAgent


class IntegratorAgent(BaseAgent):
    """Integrates all builder outputs and reviewer feedback into final deliverables."""

    def __init__(self, agent_id: str = "integrator_001", name: str = "Integrator Alpha"):
        super().__init__(agent_id, name, role="integrator")

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        input_data should contain:
          - builder_outputs: list of builder output dicts
          - review_report: reviewer output dict
        """
        builder_outputs: List[Dict] = input_data.get("builder_outputs", [])
        review_report: Dict = input_data.get("review_report", {})

        # Collect all source files
        all_source_files = []
        sample_output_data = {}
        execution_logs = []

        for bo in builder_outputs:
            for sf in bo.get("source_files", []):
                all_source_files.append(sf)
            if "sample_output_data" in bo:
                sample_output_data.update(
                    bo["sample_output_data"]
                    if isinstance(bo["sample_output_data"], dict)
                    else {"data": bo["sample_output_data"]}
                )
            if "execution_log" in bo:
                execution_logs.append(bo["execution_log"])

        integration_log = [
            f"[{datetime.utcnow().isoformat()}] Integration started",
            f"  - Collected {len(all_source_files)} source files",
            f"  - Reviewer approved: {review_report.get('approved', 'N/A')}",
        ]

        if review_report.get("issues"):
            integration_log.append(f"  - Issues noted: {len(review_report['issues'])}")
            for issue in review_report["issues"]:
                integration_log.append(f"    • [{issue['severity']}] {issue['description']}")

        integration_log.append(f"[{datetime.utcnow().isoformat()}] Integration completed")

        full_execution_log = "\n".join(execution_logs + ["", "=== INTEGRATION ===", ""] + integration_log)

        # Build final deliverables in the format expected by the Validator
        deliverables = {
            "source_code": all_source_files,
            "sample_output_data": sample_output_data,
            "execution_log": full_execution_log,
        }

        result = {
            "deliverables": deliverables,
            "integration_report": "\n".join(integration_log),
            "run_instructions": (
                "1. Run `python oi_collector.py` to fetch OI data from Binance.\n"
                "2. Start the web server: `uvicorn src.main:app`\n"
                "3. Open http://localhost:8000/dashboard in your browser.\n"
                "4. The dashboard shows real-time OI data with trend charts."
            ),
        }

        return result
