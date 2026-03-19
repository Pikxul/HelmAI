"""Risk scoring and posture routes."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from shared.schemas.common import ApiResponse
from shared.schemas.risk import (
    DepartmentRisk,
    EnterpriseRiskPosture,
    RiskLevel,
    RiskScore,
    RiskTrend,
    RiskTrendDirection,
)

from app.scorer import _classify_risk, _risk_scores, _compute_risk_score, _SEED_SYSTEMS

router = APIRouter()


@router.get("/risk/scores", response_model=ApiResponse[list[RiskScore]])
async def get_all_scores() -> ApiResponse[list[RiskScore]]:
    """Get risk scores for all AI systems."""
    return ApiResponse(data=list(_risk_scores.values()))


@router.get("/risk/scores/{system_id}", response_model=ApiResponse[RiskScore])
async def get_system_score(system_id: str) -> ApiResponse[RiskScore]:
    """Get risk score breakdown for a single AI system."""
    score = _risk_scores.get(system_id)
    if not score:
        raise HTTPException(status_code=404, detail=f"Risk score for '{system_id}' not found")
    return ApiResponse(data=score)


@router.get("/risk/posture", response_model=ApiResponse[EnterpriseRiskPosture])
async def get_enterprise_posture() -> ApiResponse[EnterpriseRiskPosture]:
    """Get enterprise-wide risk posture summary."""
    scores = list(_risk_scores.values())

    if not scores:
        return ApiResponse(
            data=EnterpriseRiskPosture(
                overall_score=0,
                level=RiskLevel.LOW,
                total_systems=0,
                last_calculated=datetime.now(timezone.utc),
            )
        )

    avg_score = sum(s.overall_score for s in scores) / len(scores)

    # Systems by risk level
    by_risk: dict[str, int] = {}
    for s in scores:
        by_risk[s.level.value] = by_risk.get(s.level.value, 0) + 1

    # Department aggregation
    dept_map: dict[str, list[RiskScore]] = {}
    for s in scores:
        system_data = next((sd for sd in _SEED_SYSTEMS if sd["id"] == s.ai_system_id), None)
        if system_data:
            dept = system_data.get("department", "Unknown")
            dept_map.setdefault(dept, []).append(s)

    department_risks = []
    for dept, dept_scores in dept_map.items():
        dept_avg = sum(s.overall_score for s in dept_scores) / len(dept_scores)
        critical_count = sum(1 for s in dept_scores if s.level == RiskLevel.CRITICAL)
        department_risks.append(
            DepartmentRisk(
                department=dept,
                average_score=round(float(dept_avg), 1),
                system_count=len(dept_scores),
                critical_count=critical_count,
                level=_classify_risk(dept_avg),
            )
        )

    posture = EnterpriseRiskPosture(
        overall_score=round(float(avg_score), 1),
        level=_classify_risk(avg_score),
        total_systems=len(scores),
        systems_by_risk=by_risk,
        department_risks=department_risks,
        active_incidents=7,
        recent_violations_24h=12,
        trend=RiskTrend(
            direction=RiskTrendDirection.STABLE,
            change_percentage=-1.2,
            period_days=30,
        ),
        last_calculated=datetime.now(timezone.utc),
    )
    return ApiResponse(data=posture)


@router.post("/risk/recalculate", response_model=ApiResponse[list[RiskScore]])
async def recalculate_scores() -> ApiResponse[list[RiskScore]]:
    """Trigger recalculation of all risk scores."""
    for system_data in _SEED_SYSTEMS:
        _risk_scores[system_data["id"]] = _compute_risk_score(system_data)
    return ApiResponse(data=list(_risk_scores.values()), message="Scores recalculated")
