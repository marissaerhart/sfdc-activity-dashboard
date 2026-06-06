"""FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.dashboard import router as dashboard_router
from app.config import get_settings
from app.db.models import Base
from app.db.session import get_engine

settings = get_settings()
logging.basicConfig(level=settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    Base.metadata.create_all(get_engine())
    if settings.salesforce_configured:
        logger.info("Salesforce configured. Run `python -m app.ingestion.salesforce_pull` to sync.")
    else:
        logger.info("Running on seed data only. Run `python -m app.ingestion.seed` to populate.")
    yield


app = FastAPI(
    title="Salesforce Activity Dashboard",
    version="0.1.0",
    description="Sales rep activity analysis with team and rep filters.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/filters/options")
def filter_options() -> dict[str, list[str]]:
    """Static lookup values for the filter dropdowns.

    In production, source these from the warehouse so they stay in sync
    with the data, but for the scaffold the hardcoded list is fine.
    """
    return {
        "teams": ["Enterprise East", "Enterprise West", "Mid-Market", "SMB"],
        "families": ["Platform", "Analytics", "Security", "Services"],
        "deal_types": ["New", "Expansion", "Renewal"],
        "activity_types": ["Call", "Email", "Meeting", "Task"],
    }
