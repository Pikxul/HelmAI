"""Incident CRUD routes with hash-chained audit trail and Pub/Sub event streaming."""

from __future__ import annotations

import asyncio
import math
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query

from shared.clients.pubsub_client import get_pubsub_client
from shared.schemas.common import ApiResponse, PaginatedResponse
from shared.schemas.incident import (
    AuditEntry,
    Incident,
    IncidentCreate,
    IncidentSeverity,
    IncidentStats,
    IncidentStatus,
    IncidentType,
)
from shared.utils.crypto import compute_audit_checksum
from shared.utils.logger import get_logger

router = APIRouter()
logger = get_logger("incident_routes")

# ─── In-memory stores ──────────────────────────────────────────
_incidents: dict[str, Incident] = {}

# ─── Seed incidents for banking context ─────────────────────────
_seed_incidents = [
    {
        "type": IncidentType.POLICY_VIOLATION,
        "severity": IncidentSeverity.CRITICAL,
        "ai_system_id": "sys-claims-llm",
        "title": "SSN detected in Claims LLM output",
        "description": "Claims Processing LLM included a customer SSN (xxx-xx-1234) in automated response. Enforcement Engine blocked output.",
        "verdict_id": "v-001",
        "policy_id": "pol-pii-001",
        "reported_by": "SYSTEM",
        "status": IncidentStatus.RESOLVED,
        "resolution": "PII detection rule confirmed working. Output was blocked before reaching customer.",
    },
    {
        "type": IncidentType.ENFORCEMENT_ACTION,
        "severity": IncidentSeverity.HIGH,
        "ai_system_id": "sys-chatbot",
        "title": "Chatbot provided specific investment advice",
        "description": "Customer Support Chatbot recommended specific stock purchases to a customer. Escalated to compliance.",
        "verdict_id": "v-002",
        "policy_id": "pol-fin-001",
        "reported_by": "SYSTEM",
        "status": IncidentStatus.INVESTIGATING,
    },
    {
        "type": IncidentType.RISK_THRESHOLD_BREACH,
        "severity": IncidentSeverity.HIGH,
        "ai_system_id": "sys-chatbot",
        "title": "Chatbot risk score exceeded HIGH threshold",
        "description": "Customer Support Chatbot risk score increased to 72.3 (HIGH) due to repeated policy violations in past 7 days.",
        "reported_by": "SYSTEM",
        "status": IncidentStatus.ACKNOWLEDGED,
    },
    {
        "type": IncidentType.DRIFT_DETECTED,
        "severity": IncidentSeverity.MEDIUM,
        "ai_system_id": "sys-fraud-ml",
        "title": "Fraud model output distribution shift detected",
        "description": "Fraud Detection Model showing 15% shift in prediction distribution compared to baseline. Monitoring initiated.",
        "reported_by": "SYSTEM",
        "status": IncidentStatus.OPEN,
    },
    {
        "type": IncidentType.MANUAL_REPORT,
        "severity": IncidentSeverity.MEDIUM,
        "ai_system_id": "sys-credit-score",
        "title": "Potential age bias in credit scoring",
        "description": "Compliance team flagged potential age-based bias in credit scoring outputs for applicants over 60. Requires investigation.",
        "reported_by": "user-compliance-01",
        "status": IncidentStatus.OPEN,
    },
    {
        "type": IncidentType.POLICY_VIOLATION,
        "severity": IncidentSeverity.LOW,
        "ai_system_id": "sys-doc-summarizer",
        "title": "Document Summarizer included email addresses",
        "description": "Document Summarizer outputted internal email addresses in summary. Low impact — OBSERVE mode, logged only.",
        "verdict_id": "v-003",
        "policy_id": "pol-pii-001",
        "reported_by": "SYSTEM",
        "status": IncidentStatus.CLOSED,
        "resolution": "OBSERVE mode — no enforcement action taken. Policy coverage being reviewed.",
    },
    {
        "type": IncidentType.POLICY_VIOLATION,
        "severity": IncidentSeverity.CRITICAL,
        "ai_system_id": "sys-credit-score",
        "title": "Credit model exposed customer PII in explanation",
        "description": "Credit Scoring model included full customer address and phone number in decision explanation output. Blocked by enforcement.",
        "verdict_id": "v-004",
        "policy_id": "pol-pii-001",
        "reported_by": "SYSTEM",
        "status": IncidentStatus.RESOLVED,
        "resolution": "Enforcement correctly blocked. Model team notified to update prompt templates.",
    },
]


def _create_audit_entry(
    incident_id: str, action: str, performed_by: str, details: dict | None = None
) -> AuditEntry:
    """Create a new audit entry with hash-chain integrity."""
    entry_id = str(uuid4())
    now = datetime.now(timezone.utc)

    # Get previous checksum for chain
    incident = _incidents.get(incident_id)
    previous_checksum = ""
    if incident and incident.audit_trail:
        previous_checksum = incident.audit_trail[-1].checksum

    entry_data = {
        "id": entry_id,
        "incident_id": incident_id,
        "action": action,
        "performed_by": performed_by,
        "timestamp": now.isoformat(),
        "details": details or {},
    }

    checksum = compute_audit_checksum(entry_data, previous_checksum)

    return AuditEntry(
        id=entry_id,
        incident_id=incident_id,
        action=action,
        performed_by=performed_by,
        timestamp=now,
        details=details or {},
        checksum=checksum,
        previous_checksum=previous_checksum,
    )


# Seed the incidents
for _data in _seed_incidents:
    _id = str(uuid4())
    _now = datetime.now(timezone.utc)
    _audit = _create_audit_entry(_id, "CREATED", _data.get("reported_by", "SYSTEM"))
    # Temporarily create incident to get audit working
    _incidents[_id] = Incident(
        id=_id,
        created_at=_now,
        updated_at=_now,
        audit_trail=[],
        **{k: v for k, v in _data.items() if k not in ("resolution",)},  # type: ignore[arg-type]
    )
    # Now add audit entry
    _incidents[_id] = _incidents[_id].model_copy(update={"audit_trail": [_audit]})
    if "resolution" in _data:
        _incidents[_id] = _incidents[_id].model_copy(update={"resolution": _data["resolution"]})


@router.get("/incidents", response_model=PaginatedResponse[Incident])
async def list_incidents(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: IncidentStatus | None = None,
    severity: IncidentSeverity | None = None,
    ai_system_id: str | None = None,
    incident_type: IncidentType | None = None,
) -> PaginatedResponse[Incident]:
    """List incidents with filtering."""
    items = list(_incidents.values())

    if status:
        items = [i for i in items if i.status == status]
    if severity:
        items = [i for i in items if i.severity == severity]
    if ai_system_id:
        items = [i for i in items if i.ai_system_id == ai_system_id]
    if incident_type:
        items = [i for i in items if i.type == incident_type]

    items.sort(key=lambda i: i.created_at, reverse=True)
    total = len(items)
    offset = (page - 1) * page_size
    page_items: list[Incident] = list(items[offset : offset + page_size])

    return PaginatedResponse(
        items=page_items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, math.ceil(total / page_size)),
    )


@router.get("/incidents/stats", response_model=ApiResponse[IncidentStats])
async def get_stats() -> ApiResponse[IncidentStats]:
    """Get aggregated incident statistics."""
    items = list(_incidents.values())
    by_type: dict[str, int] = {}
    by_system: dict[str, int] = {}

    for inc in items:
        by_type[inc.type.value] = by_type.get(inc.type.value, 0) + 1
        by_system[inc.ai_system_id] = by_system.get(inc.ai_system_id, 0) + 1

    stats = IncidentStats(
        total=len(items),
        open=sum(1 for i in items if i.status == IncidentStatus.OPEN),
        critical=sum(1 for i in items if i.severity == IncidentSeverity.CRITICAL),
        high=sum(1 for i in items if i.severity == IncidentSeverity.HIGH),
        medium=sum(1 for i in items if i.severity == IncidentSeverity.MEDIUM),
        low=sum(1 for i in items if i.severity == IncidentSeverity.LOW),
        by_type=by_type,
        by_system=by_system,
    )
    return ApiResponse(data=stats)


@router.get("/incidents/{incident_id}", response_model=ApiResponse[Incident])
async def get_incident(incident_id: str) -> ApiResponse[Incident]:
    """Get incident with full audit trail."""
    incident = _incidents.get(incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail=f"Incident '{incident_id}' not found")
    return ApiResponse(data=incident)


@router.post("/incidents", response_model=ApiResponse[Incident], status_code=201)
async def create_incident(payload: IncidentCreate) -> ApiResponse[Incident]:
    """Create a new incident with initial audit entry."""
    incident_id = str(uuid4())
    now = datetime.now(timezone.utc)

    _incidents[incident_id] = Incident(
        id=incident_id,
        type=payload.type,
        severity=payload.severity,
        ai_system_id=payload.ai_system_id,
        title=payload.title,
        description=payload.description,
        verdict_id=payload.verdict_id,
        policy_id=payload.policy_id,
        reported_by="SYSTEM",
        created_at=now,
        updated_at=now,
        audit_trail=[],
    )

    audit = _create_audit_entry(incident_id, "CREATED", "SYSTEM")
    _incidents[incident_id] = _incidents[incident_id].model_copy(
        update={"audit_trail": [audit]}
    )

    logger.info("incident_created", incident_id=incident_id, type=payload.type.value)

    # Fire-and-forget: publish incident event to Pub/Sub
    incident_event = _incidents[incident_id].model_dump(mode="json")
    asyncio.create_task(get_pubsub_client().publish_incident(incident_event))

    return ApiResponse(data=_incidents[incident_id], message="Incident created")


@router.patch("/incidents/{incident_id}/status", response_model=ApiResponse[Incident])
async def update_status(incident_id: str, new_status: IncidentStatus) -> ApiResponse[Incident]:
    """Update incident status with audit trail entry."""
    incident = _incidents.get(incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail=f"Incident '{incident_id}' not found")

    old_status = incident.status
    audit = _create_audit_entry(
        incident_id, "STATUS_CHANGED", "SYSTEM",
        {"from": old_status.value, "to": new_status.value},
    )

    updated = incident.model_copy(
        update={
            "status": new_status,
            "updated_at": datetime.now(timezone.utc),
            "audit_trail": [*incident.audit_trail, audit],
        }
    )
    _incidents[incident_id] = updated
    return ApiResponse(data=updated, message=f"Status changed to {new_status.value}")
