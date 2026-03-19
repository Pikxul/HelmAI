"""Observability middleware — correlation IDs, request logging, latency tracking."""

from __future__ import annotations

import time

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from shared.utils.logger import (
    correlation_id_var,
    generate_correlation_id,
    get_logger,
)

logger = get_logger("observability")


class ObservabilityMiddleware(BaseHTTPMiddleware):
    """
    Middleware that:
    1. Injects or propagates a correlation ID
    2. Logs request/response metadata
    3. Tracks latency per request
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # Propagate or generate correlation ID
        cid = request.headers.get("X-Correlation-ID", generate_correlation_id())
        correlation_id_var.set(cid)

        start_time = time.perf_counter()

        logger.info(
            "request_started",
            method=request.method,
            path=str(request.url.path),
            query=str(request.query_params),
        )

        try:
            response = await call_next(request)
        except Exception:
            latency_ms = (time.perf_counter() - start_time) * 1000
            logger.exception("request_failed", latency_ms=round(latency_ms, 2))
            raise

        latency_ms = (time.perf_counter() - start_time) * 1000

        logger.info(
            "request_completed",
            method=request.method,
            path=str(request.url.path),
            status_code=response.status_code,
            latency_ms=round(latency_ms, 2),
        )

        response.headers["X-Correlation-ID"] = cid
        response.headers["X-Response-Time-Ms"] = str(round(latency_ms, 2))

        return response
