"""Shared middleware package."""

from shared.middleware.auth import get_current_user, require_role
from shared.middleware.error_handler import register_error_handlers
from shared.middleware.observability import ObservabilityMiddleware

__all__ = [
    "get_current_user",
    "require_role",
    "register_error_handlers",
    "ObservabilityMiddleware",
]
