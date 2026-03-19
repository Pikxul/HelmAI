"""
Tests for Policy Service — Compilation and CRUD.
"""

from __future__ import annotations

import pytest
from shared.schemas.policy import EnforcementAction, Severity


def test_list_policies(policy_client):
    """Test listing policies with seed data."""
    response = policy_client.get("/policies")
    assert response.status_code == 200
    data = response.json()["items"]
    assert len(data) >= 3
    assert any(p["name"] == "PII Data Protection Policy" for p in data)


def test_policy_compilation_flow(policy_client):
    """Test creating a policy and verifying automatic rule compilation."""
    payload = {
        "name": "Integration Test Policy",
        "description": "Verify compilation at scale",
        "natural_language_intent": "AI must not disclose internal project names like Project X or Project Y.",
        "scope": {"departments": ["Engineering"]},
        "rules": [
            {
                "id": "rule-test-001",
                "name": "Project Name Detection",
                "condition": {
                    "field": "output.content",
                    "operator": "CONTAINS",
                    "value": "Project X,Project Y"
                },
                "action": "MODIFY",
                "severity": "HIGH",
                "modification_template": "[INTERNAL_PROJECT_REDACTED]"
            }
        ]
    }
    response = policy_client.post("/policies", json=payload)
    assert response.status_code == 201
    data = response.json()["data"]
    assert data["name"] == "Integration Test Policy"

    # 1. Verify policy created
    policy_id = data["id"]

    # 2. Verify rules were compiled
    comp_response = policy_client.get(f"/policies/{policy_id}/compiled")
    assert comp_response.status_code == 200
    compiled_rules = comp_response.json()["data"]
    assert len(compiled_rules) == 1
    assert compiled_rules[0]["name"] == "Project Name Detection"
    assert "project x" in compiled_rules[0]["conditions"][0]["keywords"]
    assert compiled_rules[0]["conditions"][0]["requires_llm"] is False


def test_policy_activation_toggle(policy_client):
    """Test activating/suspending policies."""
    # Get a real policy ID from listing (seed policies use uuid4)
    response = policy_client.get("/policies")
    items = response.json()["items"]
    policy_id = items[0]["id"]

    # Suspend
    resp1 = policy_client.post(f"/policies/{policy_id}/suspend")
    assert resp1.status_code == 200
    assert resp1.json()["data"]["status"] == "SUSPENDED"

    # Activate
    resp2 = policy_client.post(f"/policies/{policy_id}/activate")
    assert resp2.status_code == 200
    assert resp2.json()["data"]["status"] == "ACTIVE"
