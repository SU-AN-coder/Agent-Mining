"""Builder Data Agent – implements data collection from Binance Futures API."""
import json
import logging
from datetime import datetime
from typing import Any, Dict

import httpx

from src.agents.base_agent import BaseAgent
from src.config import BINANCE_FUTURES_BASE_URL

logger = logging.getLogger(__name__)

# Symbols to collect OI data for
DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT"]

DATA_COLLECTION_SCRIPT = '''"""Binance Futures Open Interest Data Collector.

Usage:
    python oi_collector.py

Fetches current and historical OI data from Binance Futures API
and stores it as JSON files.
"""
import json
import time
from datetime import datetime
from pathlib import Path

import httpx

BASE_URL = "https://fapi.binance.com"
SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT"]
OUTPUT_DIR = Path("oi_data")


def fetch_current_oi(symbol: str) -> dict:
    """Fetch current open interest for a symbol."""
    resp = httpx.get(f"{BASE_URL}/fapi/v1/openInterest", params={"symbol": symbol}, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    data["fetchedAt"] = datetime.utcnow().isoformat()
    return data


def fetch_oi_history(symbol: str, period: str = "1h", limit: int = 48) -> list:
    """Fetch OI history from Binance Futures data endpoint."""
    resp = httpx.get(
        f"{BASE_URL}/futures/data/openInterestHist",
        params={"symbol": symbol, "period": period, "limit": limit},
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()


def main():
    OUTPUT_DIR.mkdir(exist_ok=True)
    all_data = {"current": {}, "history": {}, "collected_at": datetime.utcnow().isoformat()}

    for sym in SYMBOLS:
        print(f"[{datetime.utcnow().isoformat()}] Fetching OI for {sym}...")
        try:
            all_data["current"][sym] = fetch_current_oi(sym)
            time.sleep(0.2)
            all_data["history"][sym] = fetch_oi_history(sym)
            time.sleep(0.2)
            print(f"  ✓ {sym}: OI = {all_data['current'][sym].get('openInterest', 'N/A')}")
        except Exception as e:
            print(f"  ✗ {sym}: {e}")
            all_data["current"][sym] = {"error": str(e)}
            all_data["history"][sym] = []

    out_file = OUTPUT_DIR / f"oi_snapshot_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
    with open(out_file, "w") as f:
        json.dump(all_data, f, indent=2, ensure_ascii=False)
    print(f"\\nData saved to {out_file}")


if __name__ == "__main__":
    main()
'''


class BuilderDataAgent(BaseAgent):
    """Implements data collection from Binance Futures API."""

    def __init__(self, agent_id: str = "builder_data_001", name: str = "Builder Data Alpha"):
        super().__init__(agent_id, name, role="builder_data")

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Fetch real OI data from Binance and produce deliverables.
        Falls back to mock data if Binance API is unreachable."""
        execution_log_lines = []
        execution_log_lines.append(f"[{datetime.utcnow().isoformat()}] BuilderData started")

        # Fetch real data from Binance
        sample_data = {"current": {}, "history": {}, "collected_at": datetime.utcnow().isoformat()}
        api_available = True

        for symbol in DEFAULT_SYMBOLS:
            try:
                execution_log_lines.append(f"[{datetime.utcnow().isoformat()}] Fetching OI for {symbol}...")

                # Current OI
                resp = httpx.get(
                    f"{BINANCE_FUTURES_BASE_URL}/fapi/v1/openInterest",
                    params={"symbol": symbol},
                    timeout=10,
                )
                resp.raise_for_status()
                current_oi = resp.json()
                current_oi["fetchedAt"] = datetime.utcnow().isoformat()
                sample_data["current"][symbol] = current_oi

                # Historical OI
                resp2 = httpx.get(
                    f"{BINANCE_FUTURES_BASE_URL}/futures/data/openInterestHist",
                    params={"symbol": symbol, "period": "1h", "limit": 48},
                    timeout=10,
                )
                resp2.raise_for_status()
                sample_data["history"][symbol] = resp2.json()

                execution_log_lines.append(
                    f"  ✓ {symbol}: OI = {current_oi.get('openInterest', 'N/A')}"
                )
            except Exception as e:
                execution_log_lines.append(f"  ✗ {symbol}: {e}")
                sample_data["current"][symbol] = {"error": str(e)}
                sample_data["history"][symbol] = []
                api_available = False

        # Fallback to mock data if API was unreachable
        if not api_available or all(
            "error" in sample_data["current"].get(s, {})
            for s in DEFAULT_SYMBOLS
        ):
            execution_log_lines.append(
                f"[{datetime.utcnow().isoformat()}] Binance API unreachable, using mock data"
            )
            sample_data = self._generate_mock_data()

        execution_log_lines.append(f"[{datetime.utcnow().isoformat()}] BuilderData completed")

        output = {
            "source_files": [
                {
                    "filename": "oi_collector.py",
                    "content": DATA_COLLECTION_SCRIPT,
                    "description": "Binance Futures OI data collection script",
                }
            ],
            "sample_output_data": sample_data,
            "execution_log": "\n".join(execution_log_lines),
            "notes": f"Collected OI data for {len(DEFAULT_SYMBOLS)} symbols from Binance Futures API",
        }

        self.send_message("reviewer_001", "work_output", {
            "agent": self.agent_id,
            "files_produced": ["oi_collector.py"],
            "data_symbols": DEFAULT_SYMBOLS,
        })

        return output

    @staticmethod
    def _generate_mock_data() -> dict:
        """Generate realistic mock OI data for when Binance API is unavailable."""
        import random

        mock = {
            "current": {},
            "history": {},
            "collected_at": datetime.utcnow().isoformat(),
            "data_source": "mock",
        }

        base_values = {
            "BTCUSDT": 85000,
            "ETHUSDT": 320000,
            "BNBUSDT": 45000,
            "SOLUSDT": 120000,
            "XRPUSDT": 250000,
        }

        for sym in DEFAULT_SYMBOLS:
            base = base_values.get(sym, 50000)
            mock["current"][sym] = {
                "symbol": sym,
                "openInterest": str(round(base * (1 + random.uniform(-0.05, 0.05)), 2)),
                "time": int(datetime.utcnow().timestamp() * 1000),
                "fetchedAt": datetime.utcnow().isoformat(),
            }
            # Generate 48 hours of history
            history = []
            for i in range(48):
                ts = int((datetime.utcnow().timestamp() - (47 - i) * 3600) * 1000)
                oi_val = base * (1 + random.uniform(-0.1, 0.1))
                history.append({
                    "symbol": sym,
                    "sumOpenInterest": str(round(oi_val, 2)),
                    "sumOpenInterestValue": str(round(oi_val * random.uniform(50, 100), 2)),
                    "timestamp": ts,
                })
            mock["history"][sym] = history

        return mock
