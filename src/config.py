import os
from datetime import datetime, timezone
from pathlib import Path

# Project root
BASE_DIR = Path(__file__).resolve().parent.parent


def utcnow() -> datetime:
    """Return current UTC time as naive datetime (SQLite compatible, deprecation-free)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)

# Database
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'agent_mining.db'}")

# LLM / OpenAI
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# Binance Futures API (public, no key required)
BINANCE_FUTURES_BASE_URL = "https://fapi.binance.com"

# Economics constants
WINNER_SHARE = 0.88       # 88% to winning team
VALIDATOR_SHARE = 0.02    # 2% to validator
PROTOCOL_SHARE = 0.10     # 10% to protocol

# Server
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
