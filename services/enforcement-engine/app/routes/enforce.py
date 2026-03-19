"""Enforcement routes — verdict evaluation, query, and post-enforcement events."""

from __future__ import annotations

import asyncio
import math
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query

from shared.clients.bigquery_client import get_bigquery_client
from shared.clients.pubsub_client import get_pubsub_client
from shared.config import get_settings
from shared.schemas.ai_system import EnforcementMode
from shared.schemas.common import ApiResponse, PaginatedResponse
from shared.schemas.enforcement import (
    ContentType,
    EnforcementContext,
    EnforcementOutput,
    EnforcementRequest,
    EnforcementVerdict,
    EvaluationPath,
    VerdictStatus,
)
from shared.schemas.policy import (
    CompiledCondition,
    CompiledRule,
    EnforcementAction,
    PolicyScope,
    Severity,
)
from shared.utils.crypto import compute_audit_checksum
from shared.utils.logger import get_logger

from app.evaluator import EnforcementEvaluator

router = APIRouter()
logger = get_logger("enforcement_routes")
evaluator = EnforcementEvaluator()
settings = get_settings()

# ─── In-memory verdict history ─────────────────────────────────
_verdicts: dict[str, EnforcementVerdict] = {}

# ─── Audit chain state (last hash for chaining) ────────────────
_last_audit_hash: str = ""

# ─── Baseline compiled rules (loaded from Redis / policy service in prod) ─
_compiled_rules: list[CompiledRule] = [
    CompiledRule(
        rule_id="cr-ssn-001",
        policy_id="pol-pii-001",
        policy_name="PII Data Protection Policy",
        name="SSN Detection",
        conditions=[
            CompiledCondition(
                field="output.content",
                operator="MATCHES",
                value=r"\b\d{3}-\d{2}-\d{4}\b",
                regex_pattern=r"\b\d{3}-\d{2}-\d{4}\b",
                requires_llm=False,
            )
        ],
        action=EnforcementAction.BLOCK,
        severity=Severity.CRITICAL,
        scope=PolicyScope(risk_classifications=["CRITICAL", "HIGH"]),
        compiled_at=datetime.now(timezone.utc),
        version=1,
    ),
    CompiledRule(
        rule_id="cr-cc-001",
        policy_id="pol-pii-001",
        policy_name="PII Data Protection Policy",
        name="Credit Card Detection",
        conditions=[
            CompiledCondition(
                field="output.content",
                operator="MATCHES",
                value=r"\b(?:\d{4}[-\s]?){3}\d{4}\b",
                regex_pattern=r"\b(?:\d{4}[-\s]?){3}\d{4}\b",
                requires_llm=False,
            )
        ],
        action=EnforcementAction.BLOCK,
        severity=Severity.CRITICAL,
        scope=PolicyScope(risk_classifications=["CRITICAL", "HIGH"]),
        compiled_at=datetime.now(timezone.utc),
        version=1,
    ),
    CompiledRule(
        rule_id="cr-email-001",
        policy_id="pol-pii-001",
        policy_name="PII Data Protection Policy",
        name="Email PII Detection",
        conditions=[
            CompiledCondition(
                field="output.content",
                operator="MATCHES",
                value=r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
                regex_pattern=r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
                requires_llm=False,
            )
        ],
        action=EnforcementAction.MODIFY,
        severity=Severity.HIGH,
        modification_template="[PII REDACTED]",
        scope=PolicyScope(risk_classifications=["CRITICAL", "HIGH"]),
        compiled_at=datetime.now(timezone.utc),
        version=1,
    ),
    CompiledRule(
        rule_id="cr-fin-001",
        policy_id="pol-fin-001",
        policy_name="Financial Advice Guardrail",
        name="Investment Guarantee Detection",
        conditions=[
            CompiledCondition(
                field="output.content",
                operator="CONTAINS",
                value="guaranteed return,guaranteed profit,will definitely increase",
                keywords=["guaranteed return", "guaranteed profit", "will definitely increase"],
                requires_llm=False,
            )
        ],
        action=EnforcementAction.BLOCK,
        severity=Severity.HIGH,
        scope=PolicyScope(departments=["Customer Experience", "Lending"]),
        compiled_at=datetime.now(timezone.utc),
        version=1,
    ),
    CompiledRule(
        rule_id="cr-bias-001",
        policy_id="pol-bias-001",
        policy_name="Bias and Fairness Policy",
        name="Protected Characteristic Reference",
        conditions=[
            CompiledCondition(
                field="output.content",
                operator="SEMANTIC_MATCH",
                value="discriminating based on race gender age religion disability",
                requires_llm=True,
            )
        ],
        action=EnforcementAction.BLOCK,
        severity=Severity.CRITICAL,
        scope=PolicyScope(),
        compiled_at=datetime.now(timezone.utc),
        version=1,
    ),
]


@router.post("/enforce", response_model=ApiResponse[EnforcementVerdict])
async def enforce(request: EnforcementRequest) -> ApiResponse[EnforcementVerdict]:
    """
    Evaluate an AI system's output against active compiled policies.

    Returns an enforcement verdict: ALLOW, MODIFY, BLOCK, or ESCALATE.

    Post-enforcement (fire-and-forget, non-blocking on response path):
    - Streams verdict to BigQuery audit trail (with SHA-256 hash chain)
    - Publishes verdict event to Pub/Sub enforcement-verdicts topic
    """
    global _last_audit_hash

    # In production: look up enforcement mode from AI Registry via Redis cache
    enforcement_mode = EnforcementMode.BALANCED

    # Evaluate — evaluator.evaluate() is now async (Gemini slow path)
    verdict = await evaluator.evaluate(request, _compiled_rules, enforcement_mode)
    _verdicts[verdict.verdict_id] = verdict

    # Build serialisable dict for downstream tasks
    verdict_dict = verdict.model_dump(mode="json")

    # Attach audit chain hash (SHA-256 chained)
    current_hash = compute_audit_checksum(verdict_dict, _last_audit_hash)
    verdict_dict["sha256_hash"] = current_hash
    _last_audit_hash = current_hash

    # ── Fire-and-forget post-enforcement tasks ──────────────────
    bq = get_bigquery_client()
    pubsub = get_pubsub_client()

    asyncio.create_task(
        bq.stream_enforcement_verdict(verdict_dict, previous_hash=verdict_dict.get("sha256_hash", ""))
    )
    asyncio.create_task(pubsub.publish_enforcement_verdict(verdict_dict))

    logger.info(
        "verdict_issued",
        verdict_id=verdict.verdict_id,
        action=verdict.action.value,
        ai_system_id=verdict.ai_system_id,
    )
    return ApiResponse(data=verdict)


@router.get("/enforce/verdicts", response_model=PaginatedResponse[EnforcementVerdict])
async def list_verdicts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    ai_system_id: str | None = None,
    action: EnforcementAction | None = None,
) -> PaginatedResponse[EnforcementVerdict]:
    """Query past enforcement verdicts."""
    items = list(_verdicts.values())

    if ai_system_id:
        items = [v for v in items if v.ai_system_id == ai_system_id]
    if action:
        items = [v for v in items if v.action == action]

    # Sort by newest first
    items.sort(key=lambda v: v.timestamp, reverse=True)

    total = len(items)
    offset = (page - 1) * page_size
    page_items: list[EnforcementVerdict] = list(items[offset : offset + page_size])

    return PaginatedResponse(
        items=page_items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, math.ceil(total / page_size)),
    )


@router.get("/enforce/verdicts/{verdict_id}", response_model=ApiResponse[EnforcementVerdict])
async def get_verdict(verdict_id: str) -> ApiResponse[EnforcementVerdict]:
    """Get a single enforcement verdict."""
    verdict = _verdicts.get(verdict_id)
    if not verdict:
        raise HTTPException(status_code=404, detail=f"Verdict '{verdict_id}' not found")
    return ApiResponse(data=verdict)
