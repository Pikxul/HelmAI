"""Incident and audit trail schemas with hash-chained integrity."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


class IncidentType(str, Enum):
    POLICY_VIOLATION = "POLICY_VIOLATION"
    ENFORCEMENT_ACTION = "ENFORCEMENT_ACTION"
    RISK_THRESHOLD_BREACH = "RISK_THRESHOLD_BREACH"
    MANUAL_REPORT = "MANUAL_REPORT"
    DRIFT_DETECTED = "DRIFT_DETECTED"
    TAMPER_DETECTED = "TAMPER_DETECTED"


class IncidentStatus(str, Enum):
    OPEN = "OPEN"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    INVESTIGATING = "INVESTIGATING"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


class IncidentSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class AuditEntry(BaseModel):
    """
    Immutable audit entry with hash-chain integrity.

    checksum = SHA-256(canonical_json(data) + previous_checksum)
    """

    id: str
    incident_id: str
    action: str
    performed_by: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    details: dict[str, object] = Field(default_factory=dict)
    checksum: str = ""
    previous_checksum: str = ""


class Incident(BaseModel):
    """Full incident record."""

    id: str
    type: IncidentType
    severity: IncidentSeverity
    ai_system_id: str
    title: str
    description: str
    verdict_id: str | None = None
    policy_id: str | None = None
    reported_by: str  # "SYSTEM" or user ID
    status: IncidentStatus = IncidentStatus.OPEN
    assigned_to: str | None = None
    resolution: str | None = None
    created_at: datetime
    updated_at: datetime
    audit_trail: list[AuditEntry] = Field(default_factory=list)


class IncidentCreate(BaseModel):
    """Create a new incident."""

    type: IncidentType
    severity: IncidentSeverity
    ai_system_id: str
    title: str = Field(min_length=5, max_length=300)
    description: str = Field(max_length=5000)
    verdict_id: str | None = None
    policy_id: str | None = None


class IncidentStats(BaseModel):
    """Aggregated incident statistics."""

    total: int = 0
    open: int = 0
    critical: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0
    mean_resolution_hours: float | None = None
    by_type: dict[str, int] = Field(default_factory=dict)
    by_system: dict[str, int] = Field(default_factory=dict)
