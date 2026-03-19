"""Enforcement engine schemas — request, verdict, violations."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field

from shared.schemas.policy import EnforcementAction, Severity


class ContentType(str, Enum):
    TEXT = "TEXT"
    JSON = "JSON"
    CODE = "CODE"
    STRUCTURED = "STRUCTURED"


class EvaluationPath(str, Enum):
    DETERMINISTIC = "DETERMINISTIC"
    CONTEXTUAL = "CONTEXTUAL"
    HYBRID = "HYBRID"


class VerdictStatus(str, Enum):
    NORMAL = "NORMAL"
    DEGRADED = "DEGRADED"  # LLM unavailable, deterministic-only


class EnforcementOutput(BaseModel):
    """The AI output to be evaluated."""

    content: str
    content_type: ContentType = ContentType.TEXT
    metadata: dict[str, object] = Field(default_factory=dict)


class EnforcementContext(BaseModel):
    """Contextual information for adaptive enforcement."""

    user_id: str
    user_role: str
    geography: str = "US"
    department: str = ""
    session_id: str = ""
    input_prompt: str | None = None
    business_domain: str = ""


class EnforcementRequest(BaseModel):
    """Request to evaluate an AI system's output against active policies."""

    request_id: str
    ai_system_id: str
    output: EnforcementOutput
    context: EnforcementContext
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Violation(BaseModel):
    """A single policy violation detected during enforcement."""

    rule_id: str
    policy_id: str
    policy_name: str
    rule_name: str
    severity: Severity
    explanation: str
    confidence: float = Field(ge=0.0, le=1.0)
    rule_action: EnforcementAction | None = None  # The rule's configured action


class EnforcementVerdict(BaseModel):
    """The enforcement verdict returned after evaluation."""

    verdict_id: str
    request_id: str
    ai_system_id: str
    action: EnforcementAction
    original_output: str
    modified_output: str | None = None
    violations: list[Violation] = Field(default_factory=list)
    evaluation_path: EvaluationPath
    verdict_status: VerdictStatus = VerdictStatus.NORMAL
    latency_ms: float
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
