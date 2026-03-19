"""
Tests for AI Registry Service.
"""

from __future__ import annotations

import pytest


def test_list_systems(ai_registry_client):
    """Test listing registered AI systems."""
    response = ai_registry_client.get("/systems")
    assert response.status_code == 200
    data = response.json()["items"]
    assert len(data) >= 5
    assert any(s["name"] == "Claims Processing LLM" for s in data)


def test_get_system_detail(ai_registry_client):
    """Test getting a single system's metadata."""
    # Get system ID from listing (UUIDs are dynamic)
    response = ai_registry_client.get("/systems")
    items = response.json()["items"]
    claims_system = next(s for s in items if s["name"] == "Claims Processing LLM")
    system_id = claims_system["id"]

    detail_response = ai_registry_client.get(f"/systems/{system_id}")
    assert detail_response.status_code == 200
    data = detail_response.json()["data"]
    assert data["name"] == "Claims Processing LLM"
    assert data["status"] == "ACTIVE"
    assert data["enforcement_mode"] == "STRICT"


def test_create_system(ai_registry_client):
    """Test registering a new AI system."""
    payload = {
        "name": "Test Validator",
        "description": "A test AI system for validation purposes",
        "type": "LLM",
        "owner": "Test Team",
        "department": "Engineering",
        "risk_classification": "MEDIUM",
        "enforcement_mode": "BALANCED",
        "model_provider": "OpenAI",
        "model_version": "gpt-4",
        "data_classification": "INTERNAL",
        "regulatory_scope": []
    }
    response = ai_registry_client.post("/systems", json=payload)
    assert response.status_code == 201
    data = response.json()["data"]
    assert data["name"] == "Test Validator"
    assert "id" in data
