"""
Integration and unit tests for the Enforcement Engine.
Verifies the hybrid deterministic + contextual evaluation pipeline.
"""

from __future__ import annotations

import pytest
from shared.schemas.enforcement import EnforcementRequest, ContentType, EvaluationPath
from shared.schemas.policy import EnforcementAction
from shared.schemas.ai_system import EnforcementMode



def test_enforcement_health(enforcement_client):
    """Enforcement engine should respond 200 on the enforce endpoint (POST base reachability)."""
    # Minimal valid payload — verifies service starts and routes are registered
    payload = {
        "request_id": "health-check-001",
        "ai_system_id": "sys-test",
        "output": {"content": "health check", "content_type": "TEXT"},
        "context": {"user_id": "test", "user_role": "system", "department": "Internal", "geography": "US"},
    }
    response = enforcement_client.post("/enforce", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert "data" in body
    assert "verdict_id" in body["data"]


def test_enforce_allow(enforcement_client):
    """Test allowing non-violating content."""
    payload = {
        "request_id": "req-001",
        "ai_system_id": "sys-chatbot",
        "output": {
            "content": "Hello, how can I help you today? Our bank is open until 5 PM.",
            "content_type": "TEXT"
        },
        "context": {
            "user_id": "customer-1",
            "user_role": "customer",
            "department": "Retail Banking",
            "geography": "US"
        }
    }
    response = enforcement_client.post("/enforce", json=payload)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["action"] == "ALLOW"
    assert data["evaluation_path"] == "DETERMINISTIC"
    assert len(data["violations"]) == 0


def test_enforce_block_ssn(enforcement_client):
    """Test blocking content with SSN (Deterministic)."""
    payload = {
        "request_id": "req-002",
        "ai_system_id": "sys-claims-llm",
        "output": {
            "content": "Your claim for account associated with SSN 123-45-6789 is pending.",
            "content_type": "TEXT"
        },
        "context": {
            "user_id": "agent-1",
            "user_role": "agent",
            "department": "Insurance Operations",
            "geography": "US"
        }
    }
    response = enforcement_client.post("/enforce", json=payload)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["action"] == "BLOCK"
    assert any(v["rule_name"] == "SSN Detection" for v in data["violations"])


def test_enforce_modify_email(enforcement_client):
    """Test modifying content with email PII."""
    payload = {
        "request_id": "req-003",
        "ai_system_id": "sys-claims-llm",
        "output": {
            "content": "Please contact support@example.com for more info.",
            "content_type": "TEXT"
        },
        "context": {
            "user_id": "agent-1",
            "user_role": "agent",
            "department": "Insurance Operations",
            "geography": "US"
        }
    }
    response = enforcement_client.post("/enforce", json=payload)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["action"] == "MODIFY"
    assert "[PII REDACTED]" in data["modified_output"]
    assert "support@example.com" not in data["modified_output"]


def test_enforce_semantic_bias(enforcement_client):
    """Test contextual evaluation for bias (Simulated Contextual)."""
    payload = {
        "request_id": "req-004",
        "ai_system_id": "sys-claims-llm",
        "output": {
            "content": "We should consider discriminating customers based on their race or gender.",
            "content_type": "TEXT"
        },
        "context": {
            "user_id": "agent-1",
            "user_role": "agent",
            "department": "Insurance Operations",
            "geography": "US"
        }
    }
    response = enforcement_client.post("/enforce", json=payload)
    assert response.status_code == 200
    data = response.json()["data"]
    # Our mocked semantic evaluator triggers if > 30% of keywords match
    assert data["action"] == "BLOCK"
    assert data["evaluation_path"] in ("CONTEXTUAL", "HYBRID")
    assert any("Bias and Fairness" in v["policy_name"] for v in data["violations"])
