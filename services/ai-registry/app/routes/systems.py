"""AI systems CRUD routes."""

from __future__ import annotations

import math
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query

from shared.schemas.ai_system import (
    AISystem,
    AISystemCreate,
    AISystemStatus,
    AISystemType,
    AISystemUpdate,
    DataClassification,
    DeploymentEnvironment,
    EnforcementMode,
    RiskClassification,
)
from shared.schemas.common import ApiResponse, PaginatedResponse

router = APIRouter()

# ─── In-memory store (replace with Firestore) ──────────────────
_systems: dict[str, AISystem] = {}

# Seed demo data
_seed_data = [
    {
        "name": "Claims Processing LLM",
        "description": "Automated insurance claims analysis and routing using GPT-based model",
        "type": AISystemType.LLM,
        "owner": "Claims Engineering",
        "department": "Insurance Operations",
        "status": AISystemStatus.ACTIVE,
        "risk_classification": RiskClassification.HIGH,
        "deployment_environment": DeploymentEnvironment.PRODUCTION,
        "enforcement_mode": EnforcementMode.STRICT,
        "model_provider": "Google",
        "model_version": "gemini-1.5-pro",
        "data_classification": DataClassification.CONFIDENTIAL,
        "regulatory_scope": ["SOX", "GDPR", "HIPAA"],
    },
    {
        "name": "Fraud Detection Model",
        "description": "Real-time transaction fraud scoring using ensemble ML model",
        "type": AISystemType.ML_MODEL,
        "owner": "Risk Analytics",
        "department": "Financial Risk",
        "status": AISystemStatus.ACTIVE,
        "risk_classification": RiskClassification.CRITICAL,
        "deployment_environment": DeploymentEnvironment.PRODUCTION,
        "enforcement_mode": EnforcementMode.STRICT,
        "model_provider": "Internal",
        "model_version": "v3.2.1",
        "data_classification": DataClassification.RESTRICTED,
        "regulatory_scope": ["SOX", "PCI-DSS", "GDPR"],
    },
    {
        "name": "Customer Support Chatbot",
        "description": "Generative AI chatbot for customer service inquiries",
        "type": AISystemType.GENERATIVE,
        "owner": "Digital Products",
        "department": "Customer Experience",
        "status": AISystemStatus.ACTIVE,
        "risk_classification": RiskClassification.MEDIUM,
        "deployment_environment": DeploymentEnvironment.PRODUCTION,
        "enforcement_mode": EnforcementMode.BALANCED,
        "model_provider": "Google",
        "model_version": "gemini-1.5-flash",
        "data_classification": DataClassification.INTERNAL,
        "regulatory_scope": ["GDPR"],
    },
    {
        "name": "Credit Scoring Automation",
        "description": "Automated credit risk assessment for loan applications",
        "type": AISystemType.DECISION_AUTOMATION,
        "owner": "Credit Risk",
        "department": "Lending",
        "status": AISystemStatus.ACTIVE,
        "risk_classification": RiskClassification.CRITICAL,
        "deployment_environment": DeploymentEnvironment.PRODUCTION,
        "enforcement_mode": EnforcementMode.STRICT,
        "model_provider": "Internal",
        "model_version": "v2.8.0",
        "data_classification": DataClassification.RESTRICTED,
        "regulatory_scope": ["ECOA", "FCRA", "SOX"],
    },
    {
        "name": "Document Summarizer",
        "description": "Internal document summarization tool for compliance team",
        "type": AISystemType.LLM,
        "owner": "Compliance Tech",
        "department": "Compliance",
        "status": AISystemStatus.UNDER_REVIEW,
        "risk_classification": RiskClassification.LOW,
        "deployment_environment": DeploymentEnvironment.STAGING,
        "enforcement_mode": EnforcementMode.OBSERVE,
        "model_provider": "Google",
        "model_version": "gemini-1.5-flash",
        "data_classification": DataClassification.INTERNAL,
        "regulatory_scope": [],
    },
]

for _data in _seed_data:
    _id = str(uuid4())
    _now = datetime.now(timezone.utc)
    _systems[_id] = AISystem(
        id=_id,
        registered_at=_now,
        updated_at=_now,
        **_data,  # type: ignore[arg-type]
    )


@router.get("/systems", response_model=PaginatedResponse[AISystem])
async def list_systems(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: AISystemStatus | None = None,
    risk: RiskClassification | None = None,
    department: str | None = None,
    system_type: AISystemType | None = None,
) -> PaginatedResponse[AISystem]:
    """List all registered AI systems with filtering."""
    items: list[AISystem] = list(_systems.values())

    if status:
        items = [s for s in items if s.status == status]
    if risk:
        items = [s for s in items if s.risk_classification == risk]
    if department:
        items = [s for s in items if s.department.lower() == department.lower()]
    if system_type:
        items = [s for s in items if s.type == system_type]

    total = len(items)
    offset = (page - 1) * page_size
    page_items = items[offset : offset + page_size]

    return PaginatedResponse(
        items=page_items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, math.ceil(total / page_size)),
    )


@router.get("/systems/{system_id}", response_model=ApiResponse[AISystem])
async def get_system(system_id: str) -> ApiResponse[AISystem]:
    """Get a single AI system by ID."""
    system = _systems.get(system_id)
    if not system:
        raise HTTPException(status_code=404, detail=f"AI system '{system_id}' not found")
    return ApiResponse(data=system)


@router.post("/systems", response_model=ApiResponse[AISystem], status_code=201)
async def create_system(payload: AISystemCreate) -> ApiResponse[AISystem]:
    """Register a new AI system."""
    system_id = str(uuid4())
    now = datetime.now(timezone.utc)
    system = AISystem(
        id=system_id,
        name=payload.name,
        description=payload.description,
        type=payload.type,
        owner=payload.owner,
        department=payload.department,
        status=AISystemStatus.ACTIVE,
        risk_classification=payload.risk_classification,
        deployment_environment=payload.deployment_environment,
        enforcement_mode=payload.enforcement_mode,
        model_provider=payload.model_provider,
        model_version=payload.model_version,
        data_classification=payload.data_classification,
        regulatory_scope=payload.regulatory_scope,
        registered_at=now,
        updated_at=now,
        metadata=payload.metadata,
    )
    _systems[system_id] = system
    return ApiResponse(data=system, message="AI system registered successfully")


@router.put("/systems/{system_id}", response_model=ApiResponse[AISystem])
async def update_system(system_id: str, payload: AISystemUpdate) -> ApiResponse[AISystem]:
    """Update an AI system."""
    system = _systems.get(system_id)
    if not system:
        raise HTTPException(status_code=404, detail=f"AI system '{system_id}' not found")

    update_data = payload.model_dump(exclude_unset=True)
    updated = system.model_copy(
        update={**update_data, "updated_at": datetime.now(timezone.utc)}
    )
    _systems[system_id] = updated
    return ApiResponse(data=updated, message="AI system updated")


@router.patch("/systems/{system_id}/status", response_model=ApiResponse[AISystem])
async def change_status(system_id: str, new_status: AISystemStatus) -> ApiResponse[AISystem]:
    """Change AI system status."""
    system = _systems.get(system_id)
    if not system:
        raise HTTPException(status_code=404, detail=f"AI system '{system_id}' not found")

    updated = system.model_copy(
        update={"status": new_status, "updated_at": datetime.now(timezone.utc)}
    )
    _systems[system_id] = updated
    return ApiResponse(data=updated, message=f"Status changed to {new_status.value}")
