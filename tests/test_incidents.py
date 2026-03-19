"""
Tests for Incident Service — Audit Logging and Hash Chaining.
"""

from __future__ import annotations

import pytest
from shared.schemas.incident import IncidentType, IncidentSeverity, IncidentStatus


def test_list_incidents(incident_client):
    """Test listing incidents with seed data."""
    response = incident_client.get("/incidents")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 7
    assert len(data["items"]) > 0


def test_incident_stats(incident_client):
    """Test incident statistics aggregation."""
    response = incident_client.get("/incidents/stats")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] >= 7
    assert "critical" in data


def test_create_incident_integrity(incident_client):
    """Test incident creation and initial hash-chained audit entry."""
    payload = {
        "type": IncidentType.POLICY_VIOLATION,
        "severity": IncidentSeverity.CRITICAL,
        "ai_system_id": "sys-test-unit",
        "title": "Test Incident",
        "description": "Verification of hash-chaining logic",
    }
    response = incident_client.post("/incidents", json=payload)
    assert response.status_code == 201
    data = response.json()["data"]
    assert data["title"] == "Test Incident"
    
    # Verify audit trail
    assert len(data["audit_trail"]) == 1
    audit = data["audit_trail"][0]
    assert audit["action"] == "CREATED"
    assert audit["checksum"] != ""
    assert audit["previous_checksum"] == ""


def test_update_status_chaining(incident_client):
    """Test status update preserves and extends the hash chain."""
    # 1. Get an existing incident
    response = incident_client.get("/incidents")
    incident_id = response.json()["items"][0]["id"]
    
    # 2. Update status
    update_response = incident_client.patch(
        f"/incidents/{incident_id}/status",
        params={"new_status": "INVESTIGATING"}
    )
    assert update_response.status_code == 200
    data = update_response.json()["data"]
    assert data["status"] == "INVESTIGATING"
    
    # 3. Verify audit chain
    assert len(data["audit_trail"]) >= 2
    last_entry = data["audit_trail"][-1]
    prev_entry = data["audit_trail"][-2]
    
    assert last_entry["action"] == "STATUS_CHANGED"
    assert last_entry["previous_checksum"] == prev_entry["checksum"]
    assert last_entry["checksum"] != prev_entry["checksum"]
