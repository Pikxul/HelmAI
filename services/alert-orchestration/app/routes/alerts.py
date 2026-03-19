"""Alert orchestration routes — event routing, channel configuration, escalation."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from shared.schemas.common import ApiResponse
from shared.utils.logger import get_logger

router = APIRouter()
logger = get_logger("alert_routes")


class AlertChannel(str, Enum):
    WEBHOOK = "WEBHOOK"
    EMAIL = "EMAIL"
    DASHBOARD = "DASHBOARD"
    SLACK = "SLACK"
    PAGERDUTY = "PAGERDUTY"


class AlertPriority(str, Enum):
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"
    P4 = "P4"


class AlertRule(BaseModel):
    """Alert routing rule — maps events to channels."""

    id: str
    name: str
    event_type: str
    severity_filter: list[str] = Field(default_factory=list)
    channels: list[AlertChannel]
    priority: AlertPriority
    enabled: bool = True
    escalation_minutes: int = 30
    escalation_target: str | None = None

    def __init__(self, **data: object) -> None:
        super().__init__(**data)


class Alert(BaseModel):
    """An alert sent through a channel."""

    id: str
    rule_id: str
    event_type: str
    title: str
    message: str
    priority: AlertPriority
    channels_notified: list[str]
    created_at: datetime
    acknowledged: bool = False

    def __init__(self, **data: object) -> None:
        super().__init__(**data)


# ─── Seed alert routing rules ──────────────────────────────────
_rules: dict[str, AlertRule] = {}
_alerts: list[Alert] = []

_seed_rules = [
    AlertRule(
        id="ar-001",
        name="Critical Violation Alert",
        event_type="POLICY_VIOLATION",
        severity_filter=["CRITICAL"],
        channels=[AlertChannel.DASHBOARD, AlertChannel.WEBHOOK, AlertChannel.PAGERDUTY],
        priority=AlertPriority.P1,
        escalation_minutes=15,
        escalation_target="security-team",
    ),
    AlertRule(
        id="ar-002",
        name="High Violation Alert",
        event_type="POLICY_VIOLATION",
        severity_filter=["HIGH"],
        channels=[AlertChannel.DASHBOARD, AlertChannel.WEBHOOK],
        priority=AlertPriority.P2,
        escalation_minutes=30,
        escalation_target="compliance-team",
    ),
    AlertRule(
        id="ar-003",
        name="Risk Threshold Breach",
        event_type="RISK_THRESHOLD_BREACH",
        severity_filter=["CRITICAL", "HIGH"],
        channels=[AlertChannel.DASHBOARD, AlertChannel.EMAIL],
        priority=AlertPriority.P2,
        escalation_minutes=60,
    ),
    AlertRule(
        id="ar-004",
        name="Enforcement Block Notification",
        event_type="ENFORCEMENT_ACTION",
        severity_filter=["CRITICAL", "HIGH", "MEDIUM"],
        channels=[AlertChannel.DASHBOARD],
        priority=AlertPriority.P3,
    ),
    AlertRule(
        id="ar-005",
        name="Drift Detection Alert",
        event_type="DRIFT_DETECTED",
        severity_filter=["MEDIUM", "HIGH", "CRITICAL"],
        channels=[AlertChannel.DASHBOARD, AlertChannel.EMAIL],
        priority=AlertPriority.P3,
        escalation_minutes=120,
    ),
]

for _rule in _seed_rules:
    _rules[_rule.id] = _rule


class EventPayload(BaseModel):
    """Incoming event to process."""

    event_type: str
    severity: str
    title: str
    message: str
    ai_system_id: str
    metadata: dict[str, object] = Field(default_factory=dict)


@router.get("/alerts/rules", response_model=ApiResponse[list[AlertRule]])
async def list_rules() -> ApiResponse[list[AlertRule]]:
    """List all alert routing rules."""
    return ApiResponse(data=list(_rules.values()))


@router.get("/alerts/rules/{rule_id}", response_model=ApiResponse[AlertRule])
async def get_rule(rule_id: str) -> ApiResponse[AlertRule]:
    """Get a specific alert rule."""
    rule = _rules.get(rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail=f"Alert rule '{rule_id}' not found")
    return ApiResponse(data=rule)


@router.post("/alerts/process", response_model=ApiResponse[list[Alert]])
async def process_event(event: EventPayload) -> ApiResponse[list[Alert]]:
    """
    Process an incoming event — match alert rules and send to channels.

    In production, this receives events from Pub/Sub subscribers.
    """
    matched_alerts: list[Alert] = []

    for rule in _rules.values():
        if not rule.enabled:
            continue
        if rule.event_type != event.event_type:
            continue
        if rule.severity_filter and event.severity not in rule.severity_filter:
            continue

        alert = Alert(
            id=str(uuid4()),
            rule_id=rule.id,
            event_type=event.event_type,
            title=event.title,
            message=event.message,
            priority=rule.priority,
            channels_notified=[c.value for c in rule.channels],
            created_at=datetime.now(timezone.utc),
        )
        matched_alerts.append(alert)
        _alerts.append(alert)

        logger.info(
            "alert_dispatched",
            alert_id=alert.id,
            rule_name=rule.name,
            channels=[c.value for c in rule.channels],
            priority=rule.priority.value,
        )

    return ApiResponse(
        data=matched_alerts,
        message=f"Matched {len(matched_alerts)} alert rules",
    )


@router.get("/alerts/history", response_model=ApiResponse[list[Alert]])
async def alert_history() -> ApiResponse[list[Alert]]:
    """Get recent alert history."""
    alerts_list: list[Alert] = list(_alerts)[-50:]
    return ApiResponse(data=alerts_list)
