"""
Tests for Gateway Service — Authentication and Routing.
"""

from __future__ import annotations

import pytest


def test_gateway_health(gateway_client):
    """Test health check route."""
    response = gateway_client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_gateway_auth_login(gateway_client):
    """Test login with seeded admin credentials."""
    payload = {
        "email": "admin@helmai.io",
        "password": "admin123456"
    }
    response = gateway_client.post("/auth/login", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_gateway_auth_profile_authenticated(gateway_client, admin_headers):
    """Test protected profile route with valid token."""
    response = gateway_client.get("/auth/me", headers=admin_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "admin@helmai.io"
    assert data["role"] == "SUPER_ADMIN"


def test_gateway_auth_profile_unauthenticated(gateway_client):
    """Test protected profile route without token."""
    response = gateway_client.get("/auth/me")
    assert response.status_code in (401, 403)


def test_gateway_proxy_unauthorized(gateway_client):
    """Test proxy routing without credentials."""
    # Attempting to access policy service via proxy
    response = gateway_client.get("/api/v1/policies")
    assert response.status_code in (401, 403)
