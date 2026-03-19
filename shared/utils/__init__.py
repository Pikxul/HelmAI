"""Shared utility package."""

from shared.utils.crypto import compute_audit_checksum, generate_api_key, generate_request_id
from shared.utils.errors import (
    AuthenticationError,
    AuthorizationError,
    HelmAIError,
    NotFoundError,
    PolicyViolationError,
    RateLimitError,
    ServiceUnavailableError,
    ValidationError,
)
from shared.utils.logger import get_logger, setup_logging

__all__ = [
    "compute_audit_checksum",
    "generate_api_key",
    "generate_request_id",
    "AuthenticationError",
    "AuthorizationError",
    "HelmAIError",
    "NotFoundError",
    "PolicyViolationError",
    "RateLimitError",
    "ServiceUnavailableError",
    "ValidationError",
    "get_logger",
    "setup_logging",
]
