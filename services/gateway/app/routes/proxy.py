"""API proxy — routes requests to downstream microservices."""

from __future__ import annotations

from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, Request, Response

from shared.config import get_settings
from shared.middleware.auth import get_current_user
from shared.schemas.auth import TokenPayload
from shared.utils.logger import get_correlation_id, get_logger

router = APIRouter()
logger = get_logger("proxy")

# Service route mapping
SERVICE_MAP: dict[str, str] = {
    "registry": "AI_REGISTRY_URL",
    "policies": "POLICY_SERVICE_URL",
    "enforce": "ENFORCEMENT_ENGINE_URL",
    "risk": "RISK_ENGINE_URL",
    "incidents": "INCIDENT_SERVICE_URL",
    "alerts": "ALERT_ORCHESTRATION_URL",
}


def _resolve_service_url(path: str) -> tuple[str, str]:
    """Resolve a proxy path to a service URL + remaining path."""
    settings = get_settings()
    parts = path.strip("/").split("/", 1)
    service_key = parts[0]
    remaining = f"/{parts[1]}" if len(parts) > 1 else "/"

    url_attr = SERVICE_MAP.get(service_key)
    if not url_attr:
        return "", remaining

    base_url: str = getattr(settings, url_attr)
    return base_url, remaining


@router.api_route(
    "/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
)
async def proxy_request(
    path: str,
    request: Request,
    current_user: Annotated[TokenPayload, Depends(get_current_user)],
) -> Response:
    """Forward authenticated requests to downstream services."""
    base_url, remaining_path = _resolve_service_url(path)

    if not base_url:
        return Response(
            content='{"error": {"code": "NOT_FOUND", "message": "Service route not found"}}',
            status_code=404,
            media_type="application/json",
        )

    target_url = f"{base_url}{remaining_path}"
    if request.query_params:
        target_url += f"?{request.query_params}"

    headers = {
        "X-Correlation-ID": get_correlation_id(),
        "X-User-ID": current_user.sub,
        "X-User-Email": current_user.email,
        "X-User-Role": current_user.role.value,
        "Content-Type": request.headers.get("Content-Type", "application/json"),
    }

    body = await request.body()

    logger.info(
        "proxying_request",
        target=target_url,
        method=request.method,
        user_id=current_user.sub,
    )

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.request(
                method=request.method,
                url=target_url,
                headers=headers,
                content=body if body else None,
            )
            return Response(
                content=response.content,
                status_code=response.status_code,
                media_type=response.headers.get("content-type", "application/json"),
            )
        except httpx.ConnectError:
            logger.error("service_unavailable", target=target_url)
            return Response(
                content='{"error": {"code": "SERVICE_UNAVAILABLE", "message": "Downstream service unreachable"}}',
                status_code=503,
                media_type="application/json",
            )
        except httpx.TimeoutException:
            logger.error("service_timeout", target=target_url)
            return Response(
                content='{"error": {"code": "GATEWAY_TIMEOUT", "message": "Downstream service timeout"}}',
                status_code=504,
                media_type="application/json",
            )
