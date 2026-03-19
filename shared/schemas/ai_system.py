"""AI system registry schemas."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class AISystemType(str, Enum):
    LLM = "LLM"
    ML_MODEL = "ML_MODEL"
    GENERATIVE = "GENERATIVE"
    DECISION_AUTOMATION = "DECISION_AUTOMATION"


class AISystemStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    DECOMMISSIONED = "DECOMMISSIONED"
    UNDER_REVIEW = "UNDER_REVIEW"


class RiskClassification(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class DeploymentEnvironment(str, Enum):
    PRODUCTION = "PRODUCTION"
    STAGING = "STAGING"
    DEVELOPMENT = "DEVELOPMENT"


class DataClassification(str, Enum):
    PUBLIC = "PUBLIC"
    INTERNAL = "INTERNAL"
    CONFIDENTIAL = "CONFIDENTIAL"
    RESTRICTED = "RESTRICTED"


class EnforcementMode(str, Enum):
    """Per-system enforcement mode."""

    STRICT = "STRICT"         # Fail-closed on timeout/error, block violations
    BALANCED = "BALANCED"     # Best-effort enforcement, allow on degraded
    OBSERVE = "OBSERVE"       # Log-only, never block (shadow mode)


class AISystem(BaseModel):
    """Full AI system registry record."""

    id: str
    name: str
    description: str
    type: AISystemType
    owner: str
    department: str
    status: AISystemStatus
    risk_classification: RiskClassification
    deployment_environment: DeploymentEnvironment
    enforcement_mode: EnforcementMode = EnforcementMode.BALANCED
    model_provider: str
    model_version: str
    data_classification: DataClassification
    regulatory_scope: list[str] = Field(default_factory=list)
    last_audit_date: datetime | None = None
    registered_at: datetime
    updated_at: datetime
    metadata: dict[str, object] = Field(default_factory=dict)


class AISystemCreate(BaseModel):
    """Request to register a new AI system."""

    name: str = Field(min_length=3, max_length=200)
    description: str = Field(max_length=2000)
    type: AISystemType
    owner: str
    department: str
    risk_classification: RiskClassification = RiskClassification.MEDIUM
    deployment_environment: DeploymentEnvironment = DeploymentEnvironment.DEVELOPMENT
    enforcement_mode: EnforcementMode = EnforcementMode.BALANCED
    model_provider: str
    model_version: str
    data_classification: DataClassification = DataClassification.INTERNAL
    regulatory_scope: list[str] = Field(default_factory=list)
    metadata: dict[str, object] = Field(default_factory=dict)


class AISystemUpdate(BaseModel):
    """Partial update for an AI system."""

    name: str | None = None
    description: str | None = None
    status: AISystemStatus | None = None
    risk_classification: RiskClassification | None = None
    deployment_environment: DeploymentEnvironment | None = None
    enforcement_mode: EnforcementMode | None = None
    model_version: str | None = None
    data_classification: DataClassification | None = None
    regulatory_scope: list[str] | None = None
    metadata: dict[str, object] | None = None
