"""Global error handler registration for FastAPI apps."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from shared.utils.errors import HelmAIError
from shared.utils.logger import get_correlation_id, get_logger

logger = get_logger("error_handler")


def register_error_handlers(app: FastAPI) -> None:
    """Register global exception handlers on a FastAPI application."""

    @app.exception_handler(HelmAIError)
    async def helmai_error_handler(request: Request, exc: HelmAIError) -> JSONResponse:
        logger.warning(
            "HelmAI error",
            error_code=exc.error_code,
            message=exc.message,
            status_code=exc.status_code,
            path=str(request.url),
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "success": False,
                "error": exc.to_dict()["error"],
                "correlation_id": get_correlation_id(),
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "Unhandled exception",
            path=str(request.url),
            error=str(exc),
        )
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected error occurred",
                    "details": {},
                },
                "correlation_id": get_correlation_id(),
            },
        )
