"""
Tests for Risk Engine — Dynamic Scoring and Posture.
"""

from __future__ import annotations

import pytest


def test_risk_scores_all(risk_client):
    """Test retrieving all risk scores."""
    response = risk_client.get("/risk/scores")
    assert response.status_code == 200
    data = response.json()["data"]
    assert len(data) >= 5
    assert any(s["ai_system_id"] == "sys-claims-llm" for s in data)


def test_risk_score_detail(risk_client):
    """Test risk score breakdown for a specific system."""
    response = risk_client.get("/risk/scores/sys-claims-llm")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["ai_system_id"] == "sys-claims-llm"
    assert "overall_score" in data
    assert "factors" in data
    assert len(data["factors"]) == 8


def test_enterprise_posture(risk_client):
    """Test enterprise-wide risk posture aggregation."""
    response = risk_client.get("/risk/posture")
    assert response.status_code == 200
    data = response.json()["data"]
    assert "overall_score" in data
    assert "department_risks" in data
    assert len(data["department_risks"]) > 0


def test_risk_recalculate(risk_client):
    """Test triggering risk recalculation."""
    response = risk_client.post("/risk/recalculate")
    assert response.status_code == 200
    assert "recalculated" in response.json()["message"]
