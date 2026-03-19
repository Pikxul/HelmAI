"""Policy and rule schemas with compiled DSL support."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class PolicyStatus(str, Enum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    ARCHIVED = "ARCHIVED"
    SUSPENDED = "SUSPENDED"


class RuleOperator(str, Enum):
    CONTAINS = "CONTAINS"
    NOT_CONTAINS = "NOT_CONTAINS"
    MATCHES = "MATCHES"
    SEMANTIC_MATCH = "SEMANTIC_MATCH"
    EXCEEDS_THRESHOLD = "EXCEEDS_THRESHOLD"
    BELOW_THRESHOLD = "BELOW_THRESHOLD"


class EnforcementAction(str, Enum):
    ALLOW = "ALLOW"
    MODIFY = "MODIFY"
    BLOCK = "BLOCK"
    ESCALATE = "ESCALATE"


class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class RuleCondition(BaseModel):
    """A single rule condition."""

    field: str = Field(description="Target field, e.g. 'output.content'")
    operator: RuleOperator
    value: str | float
    contextual: bool = Field(
        default=False, description="If true, requires LLM reasoning for evaluation"
    )


class PolicyRule(BaseModel):
    """An individual enforceable rule within a policy."""

    id: str
    name: str
    condition: RuleCondition
    action: EnforcementAction
    severity: Severity
    modification_template: str | None = Field(
        default=None, description="Template for MODIFY action"
    )
    escalation_target: str | None = Field(
        default=None, description="Target for ESCALATE action"
    )
    enabled: bool = True


class PolicyScope(BaseModel):
    """Defines which AI systems a policy applies to."""

    ai_system_ids: list[str] = Field(default_factory=list)
    departments: list[str] = Field(default_factory=list)
    risk_classifications: list[str] = Field(default_factory=list)
    geographies: list[str] = Field(default_factory=list)


class Policy(BaseModel):
    """Full policy record with versioning."""

    id: str
    name: str
    description: str
    natural_language_intent: str
    version: int
    status: PolicyStatus
    scope: PolicyScope
    rules: list[PolicyRule]
    created_by: str
    approved_by: str | None = None
    effective_from: datetime
    effective_to: datetime | None = None
    created_at: datetime
    updated_at: datetime


class PolicyCreate(BaseModel):
    """Create a new policy."""

    name: str = Field(min_length=3, max_length=200)
    description: str = Field(max_length=5000)
    natural_language_intent: str = Field(
        min_length=10,
        description="Plain English policy statement for LLM compilation",
    )
    scope: PolicyScope = Field(default_factory=PolicyScope)
    rules: list[PolicyRule] = Field(default_factory=list)
    effective_from: datetime | None = None
    effective_to: datetime | None = None


class PolicyUpdate(BaseModel):
    """Update a policy (creates new version)."""

    name: str | None = None
    description: str | None = None
    natural_language_intent: str | None = None
    scope: PolicyScope | None = None
    rules: list[PolicyRule] | None = None
    effective_to: datetime | None = None


# ─── Compiled Rule (Policy Compilation Layer output) ─────────

class CompiledCondition(BaseModel):
    """A compiled condition ready for fast evaluation."""

    field: str
    operator: str
    value: str | float
    regex_pattern: str | None = None
    keywords: list[str] = Field(default_factory=list)
    threshold: float | None = None
    requires_llm: bool = False


class CompiledRule(BaseModel):
    """
    A compiled rule from the Policy Compilation Layer.

    This is what gets stored in Redis and evaluated by the Enforcement Engine.
    LLM has already done its work at compile time; the rule is now deterministic
    (unless requires_llm=True for semantic matching).
    """

    rule_id: str
    policy_id: str
    policy_name: str
    name: str
    conditions: list[CompiledCondition]
    action: EnforcementAction
    severity: Severity
    modification_template: str | None = None
    escalation_target: str | None = None
    scope: PolicyScope
    compiled_at: datetime
    version: int
