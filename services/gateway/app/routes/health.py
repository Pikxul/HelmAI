"""Health check endpoints."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
async def health_check() -> dict[str, object]:
    """Service health check."""
    return {
        "status": "healthy",
        "service": "gateway",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "0.1.0",
    }


@router.get("/ready")
async def readiness_check() -> dict[str, object]:
    """Readiness probe for orchestrators."""
    return {
        "status": "ready",
        "service": "gateway",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
