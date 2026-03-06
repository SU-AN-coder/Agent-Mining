"""Dashboard & OI data API routes."""
import logging

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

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
        from src.agents.builder_dashboard import DASHBOARD_HTML
        _DASHBOARD_HTML = DASHBOARD_HTML
    return _DASHBOARD_HTML


@router.get("/dashboard", response_class=HTMLResponse)
async def serve_dashboard():
    """Serve the Binance Futures OI Dashboard."""
    return HTMLResponse(content=_get_dashboard_html())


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
        from src.agents.builder_data import BuilderDataAgent
        result = BuilderDataAgent._generate_mock_data()
        result["data_source"] = "mock"

    return result
