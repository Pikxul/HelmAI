"""HelmAI API Gateway Service — Auth, Routing, Rate Limiting."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from shared.config import get_settings
from shared.middleware.error_handler import register_error_handlers
from shared.middleware.observability import ObservabilityMiddleware
from shared.middleware.security_headers import SecurityHeadersMiddleware
from shared.utils.logger import setup_logging

from app.routes import auth, health, proxy


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan — startup and shutdown."""
    settings = get_settings()
    setup_logging(log_level=settings.LOG_LEVEL, json_output=settings.ENVIRONMENT != "development")
    yield


app = FastAPI(
    title="HelmAI Gateway",
    description="Enterprise AI Governance Platform — API Gateway",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ─── Middleware ─────────────────────────────────────────────────
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(ObservabilityMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Error Handlers ────────────────────────────────────────────
register_error_handlers(app)

# ─── Routes ────────────────────────────────────────────────────
app.include_router(health.router, tags=["Health"])
app.include_router(auth.router, prefix="/auth", tags=["Authentication"])
app.include_router(proxy.router, prefix="/api/v1", tags=["API Proxy"])
