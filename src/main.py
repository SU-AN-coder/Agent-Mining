"""Agent Mining MVP – FastAPI Application Entry Point."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from src.database import init_db
from src.routers import tasks, teams, validation, ledger, dashboard

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Initialize database tables on startup."""
    init_db()
    logging.getLogger(__name__).info("Agent Mining MVP started – DB initialized")
    yield


app = FastAPI(
    title="Agent Mining MVP",
    description=(
        "A system where multiple AI Agent teams compete to complete tasks. "
        "The best team wins rewards, distributed among agents by contribution."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# Register routers
app.include_router(tasks.router)
app.include_router(teams.router)
app.include_router(validation.router)
app.include_router(ledger.router)
app.include_router(dashboard.router)


@app.get("/", tags=["Root"])
def root():
    return {
        "service": "Agent Mining MVP",
        "version": "1.0.0",
        "docs": "/docs",
        "dashboard": "/dashboard",
        "endpoints": {
            "tasks": "/tasks",
            "ledger": "/ledger",
            "oi_data": "/api/oi-data",
            "dashboard": "/dashboard",
        },
    }
