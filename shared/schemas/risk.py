"""Risk scoring schemas with dynamic weighting and trend detection."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class RiskLevel(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class RiskTrendDirection(str, Enum):
    RISING = "RISING"
    STABLE = "STABLE"
    FALLING = "FALLING"


class RiskFactor(BaseModel):
    """Individual risk factor with its contribution."""

    name: str
    weight: float = Field(ge=0.0, le=1.0)
    raw_score: float = Field(ge=0.0, le=100.0)
    weighted_score: float = Field(ge=0.0, le=100.0)
    description: str = ""


class RiskTrend(BaseModel):
    """Risk trend over time."""

    direction: RiskTrendDirection
    change_percentage: float
    period_days: int = 30
    data_points: list[dict[str, float]] = Field(default_factory=list)


class RiskScore(BaseModel):
    """Computed risk score for an AI system."""

    ai_system_id: str
    ai_system_name: str
    overall_score: float = Field(ge=0.0, le=100.0)
    level: RiskLevel
    factors: list[RiskFactor] = Field(default_factory=list)
    trend: RiskTrend | None = None
    repeat_violation_multiplier: float = 1.0
    time_decay_applied: bool = False
    last_calculated: datetime
    next_recalculation: datetime | None = None


class DepartmentRisk(BaseModel):
    """Aggregated risk by department."""

    department: str
    average_score: float
    system_count: int
    critical_count: int
    level: RiskLevel


class EnterpriseRiskPosture(BaseModel):
    """Enterprise-wide risk summary."""

    overall_score: float = Field(ge=0.0, le=100.0)
    level: RiskLevel
    total_systems: int
    systems_by_risk: dict[str, int] = Field(default_factory=dict)
    department_risks: list[DepartmentRisk] = Field(default_factory=list)
    active_incidents: int = 0
    recent_violations_24h: int = 0
    trend: RiskTrend | None = None
    last_calculated: datetime
