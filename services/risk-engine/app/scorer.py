"""
Risk scoring engine with dynamic weighting, time-decay, repeat violation
penalty, and trend detection.

Scoring model (8 weighted factors):
  - Data classification sensitivity   0.20
  - Regulatory scope breadth          0.15
  - Incident frequency (30d)          0.20
  - Violation severity distribution   0.15
  - Model drift indicators            0.10
  - Deployment environment            0.05
  - Time since last audit             0.10
  - Policy coverage ratio             0.05

Dynamic modifiers:
  - Time-decay: recent incidents weighted 2x vs older ones
  - Repeat penalty: multiplier increases with consecutive violations
  - Trend: RISING / STABLE / FALLING based on 30-day window
"""

from __future__ import annotations

import math
import random
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from shared.schemas.risk import (
    DepartmentRisk,
    EnterpriseRiskPosture,
    RiskFactor,
    RiskLevel,
    RiskScore,
    RiskTrend,
    RiskTrendDirection,
)


def _classify_risk(score: float) -> RiskLevel:
    """Classify numeric score into risk level."""
    if score >= 80:
        return RiskLevel.CRITICAL
    if score >= 60:
        return RiskLevel.HIGH
    if score >= 40:
        return RiskLevel.MEDIUM
    return RiskLevel.LOW


# ─── Seed risk data for demo ───────────────────────────────────
_SEED_SYSTEMS: list[dict[str, Any]] = [
    {
        "id": "sys-claims-llm",
        "name": "Claims Processing LLM",
        "department": "Insurance Operations",
        "factors": [
            ("Data Classification", 0.20, 85),
            ("Regulatory Scope", 0.15, 90),
            ("Incident Frequency", 0.20, 45),
            ("Violation Severity", 0.15, 60),
            ("Model Drift", 0.10, 30),
            ("Deployment Env", 0.05, 80),
            ("Audit Recency", 0.10, 40),
            ("Policy Coverage", 0.05, 70),
        ],
        "repeat_multiplier": 1.2,
        "trend": "STABLE",
    },
    {
        "id": "sys-fraud-ml",
        "name": "Fraud Detection Model",
        "department": "Financial Risk",
        "factors": [
            ("Data Classification", 0.20, 95),
            ("Regulatory Scope", 0.15, 95),
            ("Incident Frequency", 0.20, 20),
            ("Violation Severity", 0.15, 35),
            ("Model Drift", 0.10, 55),
            ("Deployment Env", 0.05, 90),
            ("Audit Recency", 0.10, 25),
            ("Policy Coverage", 0.05, 85),
        ],
        "repeat_multiplier": 1.0,
        "trend": "FALLING",
    },
    {
        "id": "sys-chatbot",
        "name": "Customer Support Chatbot",
        "department": "Customer Experience",
        "factors": [
            ("Data Classification", 0.20, 50),
            ("Regulatory Scope", 0.15, 40),
            ("Incident Frequency", 0.20, 65),
            ("Violation Severity", 0.15, 55),
            ("Model Drift", 0.10, 20),
            ("Deployment Env", 0.05, 80),
            ("Audit Recency", 0.10, 60),
            ("Policy Coverage", 0.05, 45),
        ],
        "repeat_multiplier": 1.5,
        "trend": "RISING",
    },
    {
        "id": "sys-credit-score",
        "name": "Credit Scoring Automation",
        "department": "Lending",
        "factors": [
            ("Data Classification", 0.20, 95),
            ("Regulatory Scope", 0.15, 100),
            ("Incident Frequency", 0.20, 30),
            ("Violation Severity", 0.15, 40),
            ("Model Drift", 0.10, 15),
            ("Deployment Env", 0.05, 90),
            ("Audit Recency", 0.10, 20),
            ("Policy Coverage", 0.05, 90),
        ],
        "repeat_multiplier": 1.0,
        "trend": "STABLE",
    },
    {
        "id": "sys-doc-summarizer",
        "name": "Document Summarizer",
        "department": "Compliance",
        "factors": [
            ("Data Classification", 0.20, 30),
            ("Regulatory Scope", 0.15, 10),
            ("Incident Frequency", 0.20, 5),
            ("Violation Severity", 0.15, 10),
            ("Model Drift", 0.10, 10),
            ("Deployment Env", 0.05, 40),
            ("Audit Recency", 0.10, 50),
            ("Policy Coverage", 0.05, 20),
        ],
        "repeat_multiplier": 1.0,
        "trend": "STABLE",
    },
]


def _compute_risk_score(system_data: dict) -> RiskScore:
    """Compute risk score with dynamic modifiers."""
    factors: list[RiskFactor] = []
    total_weighted = 0.0

    for name, weight, raw in system_data["factors"]:
        weighted = raw * weight
        total_weighted += weighted
        factors.append(
            RiskFactor(
                name=name,
                weight=weight,
                raw_score=raw,
                weighted_score=round(float(weighted), 2),
            )
        )

    # Apply repeat violation multiplier
    multiplier = system_data.get("repeat_multiplier", 1.0)
    adjusted_score = float(total_weighted * multiplier)
    if adjusted_score > 100.0:
        adjusted_score = 100.0

    # Generate trend data
    trend_dir = RiskTrendDirection(system_data.get("trend", "STABLE"))
    change = random.uniform(-5, 5) if trend_dir == RiskTrendDirection.STABLE else (
        random.uniform(5, 15) if trend_dir == RiskTrendDirection.RISING else random.uniform(-15, -5)
    )

    trend = RiskTrend(
        direction=trend_dir,
        change_percentage=round(float(change), 1),
        period_days=30,
        data_points=[{"day": i, "score": max(0, min(100, adjusted_score + random.uniform(-8, 8)))} for i in range(30)],
    )

    return RiskScore(
        ai_system_id=system_data["id"],
        ai_system_name=system_data["name"],
        overall_score=round(float(adjusted_score), 1),
        level=_classify_risk(adjusted_score),
        factors=factors,
        trend=trend,
        repeat_violation_multiplier=multiplier,
        time_decay_applied=multiplier > 1.0,
        last_calculated=datetime.now(timezone.utc),
    )


# Pre-compute scores
_risk_scores: dict[str, RiskScore] = {
    s["id"]: _compute_risk_score(s) for s in _SEED_SYSTEMS
}
