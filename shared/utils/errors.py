"""Typed error hierarchy for HelmAI."""

from __future__ import annotations

from typing import Any


class HelmAIError(Exception):
    """Base exception for all HelmAI errors."""

    def __init__(
        self,
        message: str,
        error_code: str = "INTERNAL_ERROR",
        status_code: int = 500,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        self.details = details or {}
        super().__init__(self.message)

    def to_dict(self) -> dict[str, Any]:
        return {
            "error": {
                "code": self.error_code,
                "message": self.message,
                "details": self.details,
            }
        }


class AuthenticationError(HelmAIError):
    """Authentication failure."""

    def __init__(self, message: str = "Authentication failed") -> None:
        super().__init__(message, error_code="AUTH_FAILED", status_code=401)


class AuthorizationError(HelmAIError):
    """Authorization / permission failure."""

    def __init__(self, message: str = "Insufficient permissions") -> None:
        super().__init__(message, error_code="FORBIDDEN", status_code=403)


class NotFoundError(HelmAIError):
    """Resource not found."""

    def __init__(self, resource: str, resource_id: str) -> None:
        super().__init__(
            message=f"{resource} '{resource_id}' not found",
            error_code="NOT_FOUND",
            status_code=404,
            details={"resource": resource, "id": resource_id},
        )


class ValidationError(HelmAIError):
    """Input validation failure."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message, error_code="VALIDATION_ERROR", status_code=422, details=details
        )


class PolicyViolationError(HelmAIError):
    """Policy enforcement violation."""

    def __init__(
        self,
        message: str,
        policy_id: str,
        rule_id: str,
        severity: str,
    ) -> None:
        super().__init__(
            message,
            error_code="POLICY_VIOLATION",
            status_code=403,
            details={
                "policy_id": policy_id,
                "rule_id": rule_id,
                "severity": severity,
            },
        )


class ServiceUnavailableError(HelmAIError):
    """Downstream service unavailable."""

    def __init__(self, service: str) -> None:
        super().__init__(
            message=f"Service '{service}' is currently unavailable",
            error_code="SERVICE_UNAVAILABLE",
            status_code=503,
            details={"service": service},
        )


class RateLimitError(HelmAIError):
    """Rate limit exceeded."""

    def __init__(self, retry_after: int = 60) -> None:
        super().__init__(
            message="Rate limit exceeded",
            error_code="RATE_LIMITED",
            status_code=429,
            details={"retry_after_seconds": retry_after},
        )
