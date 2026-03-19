"""
HelmAI Test Configuration — Root conftest.py

Provides shared fixtures for all test modules:
- FastAPI TestClient instances per service
- Authenticated headers (JWT tokens for different roles)
- Environment setup (via pytest-env in pyproject.toml)
"""

from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path
from typing import Any, Generator

import pytest
from fastapi.testclient import TestClient

# Project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Ensure project root is in sys.path
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Clear lru_cache on settings so test env vars (from pytest-env) are picked up
from shared.config import get_settings
get_settings.cache_clear()

from shared.middleware.auth import create_access_token
from shared.schemas.auth import UserRole


# ─── Utility: Import a service's app module ───────────────────


def _import_service_app(service_dir: str) -> Any:
    """
    Import a service's main module by adding its directory to sys.path.

    Each service uses relative `from app.routes import ...`, which requires
    the service directory to be on sys.path.
    """
    service_path = str(PROJECT_ROOT / "services" / service_dir)
    if service_path not in sys.path:
        sys.path.insert(0, service_path)

    # Clear any cached 'app' module to avoid cross-service conflicts
    mods_to_remove = [k for k in sys.modules if k == "app" or k.startswith("app.")]
    for mod in mods_to_remove:
        sys.modules.pop(mod, None)

    module = importlib.import_module("app.main")
    return module


# ─── Service TestClient Fixtures ───────────────────────────────


@pytest.fixture(scope="session")
def gateway_client() -> Generator[TestClient, None, None]:
    """TestClient for the Gateway service."""
    mod = _import_service_app("gateway")
    with TestClient(mod.app, base_url="http://testserver") as client:
        yield client


@pytest.fixture(scope="session")
def ai_registry_client() -> Generator[TestClient, None, None]:
    """TestClient for the AI Registry service."""
    mod = _import_service_app("ai-registry")
    with TestClient(mod.app, base_url="http://testserver") as client:
        yield client


@pytest.fixture(scope="session")
def policy_client() -> Generator[TestClient, None, None]:
    """TestClient for the Policy service."""
    mod = _import_service_app("policy-service")
    with TestClient(mod.app, base_url="http://testserver") as client:
        yield client


@pytest.fixture(scope="session")
def enforcement_client() -> Generator[TestClient, None, None]:
    """TestClient for the Enforcement Engine."""
    mod = _import_service_app("enforcement-engine")
    with TestClient(mod.app, base_url="http://testserver") as client:
        yield client


@pytest.fixture(scope="session")
def risk_client() -> Generator[TestClient, None, None]:
    """TestClient for the Risk Engine."""
    mod = _import_service_app("risk-engine")
    with TestClient(mod.app, base_url="http://testserver") as client:
        yield client


@pytest.fixture(scope="session")
def incident_client() -> Generator[TestClient, None, None]:
    """TestClient for the Incident service."""
    mod = _import_service_app("incident-service")
    with TestClient(mod.app, base_url="http://testserver") as client:
        yield client


@pytest.fixture(scope="session")
def alert_client() -> Generator[TestClient, None, None]:
    """TestClient for the Alert Orchestration service."""
    mod = _import_service_app("alert-orchestration")
    with TestClient(mod.app, base_url="http://testserver") as client:
        yield client


# ─── Auth Fixtures ─────────────────────────────────────────────


@pytest.fixture(scope="session")
def admin_token() -> str:
    """JWT token for SUPER_ADMIN role."""
    return create_access_token(
        user_id="admin-001", email="admin@helmai.io", role=UserRole.SUPER_ADMIN
    )


@pytest.fixture(scope="session")
def auditor_token() -> str:
    """JWT token for AUDITOR role."""
    return create_access_token(
        user_id="auditor-001", email="auditor@helmai.io", role=UserRole.AUDITOR
    )


@pytest.fixture(scope="session")
def viewer_token() -> str:
    """JWT token for VIEWER role."""
    return create_access_token(
        user_id="viewer-001", email="viewer@helmai.io", role=UserRole.VIEWER
    )


@pytest.fixture(scope="session")
def admin_headers(admin_token: str) -> dict[str, str]:
    """Auth headers for admin requests."""
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture(scope="session")
def auditor_headers(auditor_token: str) -> dict[str, str]:
    """Auth headers for auditor requests."""
    return {"Authorization": f"Bearer {auditor_token}"}


@pytest.fixture(scope="session")
def viewer_headers(viewer_token: str) -> dict[str, str]:
    """Auth headers for viewer requests."""
    return {"Authorization": f"Bearer {viewer_token}"}
