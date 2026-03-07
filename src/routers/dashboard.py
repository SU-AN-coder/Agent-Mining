"""Dashboard & OI data API routes."""
import html
import logging
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from src.database import get_db
from src.models.submission import Submission
from src.models.task import Task
from src.models.validation_report import ValidationReport

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Dashboard"])

BINANCE_BASE = "https://fapi.binance.com"
SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT"]

# Cache for dashboard HTML (loaded once from agent output template)
_DASHBOARD_HTML: str | None = None


def _get_dashboard_html() -> str:
    """Return the dashboard HTML (import here to avoid circular imports)."""
    global _DASHBOARD_HTML
    if _DASHBOARD_HTML is None:
        from src.agents.builder_dashboard import _BINANCE_DASHBOARD_HTML
        _DASHBOARD_HTML = _BINANCE_DASHBOARD_HTML
    return _DASHBOARD_HTML


def _render_generic_submission_view(task_id: str, deliverables: dict) -> str:
    """Render a generic artifact viewer for non-dashboard tasks."""
    code_files = deliverables.get("source_code", [])
    review = deliverables.get("reviewer_report", {})
    data_preview = html.escape(str(deliverables.get("sample_output_data", {}))[:3000])
    log_preview = html.escape(str(deliverables.get("execution_log", ""))[:3000])
    reviewer_preview = html.escape(str(review)[:2000])

    file_items = []
    if isinstance(code_files, list):
        for sf in code_files:
            if isinstance(sf, dict):
                name = html.escape(str(sf.get("filename", "unknown")))
                file_items.append(f"<li><code>{name}</code></li>")

    files_html = "".join(file_items) if file_items else "<li>No source files</li>"

    return f"""
<!DOCTYPE html>
<html lang=\"en\">
<head>
    <meta charset=\"UTF-8\" />
    <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />
    <title>Task Dashboard - {html.escape(task_id)}</title>
    <style>
        body {{ font-family: Segoe UI, sans-serif; margin: 24px; background: #f6f8fa; color: #222; }}
        .card {{ background: white; border: 1px solid #ddd; border-radius: 8px; padding: 16px; margin-bottom: 16px; }}
        h1, h2 {{ margin: 0 0 10px 0; }}
        pre {{ white-space: pre-wrap; word-break: break-word; background: #fafafa; border: 1px solid #eee; padding: 12px; border-radius: 6px; }}
    </style>
</head>
<body>
    <h1>Task Dashboard Viewer</h1>
    <div class=\"card\">
        <h2>Task</h2>
        <div><code>{html.escape(task_id)}</code></div>
    </div>
    <div class=\"card\">
        <h2>Source Files</h2>
        <ul>{files_html}</ul>
    </div>
    <div class=\"card\">
        <h2>Sample Output Data</h2>
        <pre>{data_preview}</pre>
    </div>
    <div class=\"card\">
        <h2>Execution Log</h2>
        <pre>{log_preview}</pre>
    </div>
    <div class=\"card\">
        <h2>Reviewer Report</h2>
        <pre>{reviewer_preview}</pre>
    </div>
</body>
</html>
"""


def _pick_submission_for_dashboard(
    db: Session,
    task_id: str,
    submission_id: Optional[str] = None,
) -> Optional[Submission]:
    """Pick a submission for dashboard rendering.

    Priority:
    1) Explicit submission_id
    2) Best scored submission (if validated)
    3) Most recent submission
    """
    if submission_id:
        return (
            db.query(Submission)
            .filter(Submission.id == submission_id, Submission.task_id == task_id)
            .first()
        )

    reports = (
        db.query(ValidationReport)
        .filter(ValidationReport.task_id == task_id)
        .order_by(ValidationReport.final_score.desc(), ValidationReport.validated_at.asc())
        .all()
    )
    if reports:
        best_submission_id = reports[0].submission_id
        return (
            db.query(Submission)
            .filter(Submission.id == best_submission_id, Submission.task_id == task_id)
            .first()
        )

    return (
        db.query(Submission)
        .filter(Submission.task_id == task_id)
        .order_by(Submission.submitted_at.desc())
        .first()
    )


@router.get("/dashboard", response_class=HTMLResponse)
async def serve_dashboard():
    """Serve the Binance Futures OI Dashboard."""
    return HTMLResponse(content=_get_dashboard_html())


@router.get("/tasks/{task_id}/dashboard", response_class=HTMLResponse)
def serve_task_dashboard(
    task_id: str,
    submission_id: Optional[str] = Query(None, description="Optional submission ID override"),
    db: Session = Depends(get_db),
):
    """Serve a task-scoped dashboard based on actual submission deliverables."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

    sub = _pick_submission_for_dashboard(db, task_id, submission_id)
    if not sub:
        raise HTTPException(status_code=404, detail="No submissions available for this task")

    deliverables = sub.deliverables or {}

    # Priority 1: explicit dashboard artifact
    dashboard_html = deliverables.get("dashboard_html")
    if isinstance(dashboard_html, str) and dashboard_html.strip():
        return HTMLResponse(content=dashboard_html)

    # Priority 2: locate dashboard.html in source files
    for sf in deliverables.get("source_code", []):
        if isinstance(sf, dict):
            if str(sf.get("filename", "")).lower() == "dashboard.html":
                content = sf.get("content")
                if isinstance(content, str) and content.strip():
                    return HTMLResponse(content=content)

    # Fallback: generic viewer for arbitrary task artifacts
    return HTMLResponse(content=_render_generic_submission_view(task_id, deliverables))


@router.get("/api/oi-data")
async def get_oi_data():
    """Proxy endpoint: fetch real-time OI data from Binance Futures API.
    Falls back to mock data if Binance is unreachable."""
    result = {"current": {}, "history": {}}
    api_ok = True

    async with httpx.AsyncClient(timeout=15) as client:
        for sym in SYMBOLS:
            try:
                # Current OI
                r1 = await client.get(
                    f"{BINANCE_BASE}/fapi/v1/openInterest",
                    params={"symbol": sym},
                )
                r1.raise_for_status()
                result["current"][sym] = r1.json()

                # Historical OI (last 48 hours, 1h intervals)
                r2 = await client.get(
                    f"{BINANCE_BASE}/futures/data/openInterestHist",
                    params={"symbol": sym, "period": "1h", "limit": 48},
                )
                r2.raise_for_status()
                result["history"][sym] = r2.json()

            except Exception as e:
                logger.warning(f"Failed to fetch OI for {sym}: {e}")
                result["current"][sym] = {"error": str(e)}
                result["history"][sym] = []
                api_ok = False

    # Fallback to mock data if all API calls failed
    if not api_ok or all("error" in result["current"].get(s, {}) for s in SYMBOLS):
        from src.agents.builder_data import _generate_mock_data
        result = _generate_mock_data()
        result["data_source"] = "mock"

    return result
