"""HelmAI Incident Service — Audit Logging, Incident Management, Hash-Chained Integrity."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from shared.config import get_settings
from shared.middleware.error_handler import register_error_handlers
from shared.middleware.observability import ObservabilityMiddleware
from shared.utils.logger import setup_logging

from app.routes import incidents


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    settings = get_settings()
    setup_logging(log_level=settings.LOG_LEVEL, json_output=settings.ENVIRONMENT != "development")
    yield


app = FastAPI(
    title="HelmAI Incident Service",
    description="Incident Management and Immutable Audit Logging",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(ObservabilityMiddleware)
register_error_handlers(app)
app.include_router(incidents.router, tags=["Incidents"])
