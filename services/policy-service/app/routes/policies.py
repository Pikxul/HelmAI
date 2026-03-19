"""Policy CRUD routes with versioning, async compilation, and Redis cache wiring."""

from __future__ import annotations

import asyncio
import math
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query

from shared.clients.redis_client import PolicyCacheClient
from shared.schemas.common import ApiResponse, PaginatedResponse
from shared.schemas.policy import (
    CompiledRule,
    EnforcementAction,
    Policy,
    PolicyCreate,
    PolicyRule,
    PolicyScope,
    PolicyStatus,
    PolicyUpdate,
    RuleCondition,
    RuleOperator,
    Severity,
)
from shared.utils.logger import get_logger

from app.compiler import PolicyCompiler

router = APIRouter()
logger = get_logger("policy_routes")
compiler = PolicyCompiler()

# ─── Redis cache client (initialised lazily on first use) ──────
_cache: PolicyCacheClient | None = None


async def _get_cache() -> PolicyCacheClient:
    """Return initialised Redis client, connecting on first call."""
    global _cache
    if _cache is None:
        _cache = PolicyCacheClient()
        await _cache.connect()
    return _cache


# ─── In-memory stores (Firestore-backed in production) ─────────
_policies: dict[str, Policy] = {}
_policy_versions: dict[str, list[Policy]] = {}
_compiled_cache: dict[str, list[CompiledRule]] = {}  # local fallback

# ─── Seed policies for banking environment ──────────────────────
_seed_policies = [
    {
        "name": "PII Data Protection Policy",
        "description": "Prevents AI systems from outputting personally identifiable information",
        "natural_language_intent": "No AI system should include SSNs, credit card numbers, or personal addresses in any output. Any detected PII must be masked or blocked.",
        "scope": PolicyScope(
            departments=["Insurance Operations", "Customer Experience", "Lending"],
            risk_classifications=["CRITICAL", "HIGH"],
        ),
        "rules": [
            PolicyRule(
                id=str(uuid4()),
                name="SSN Detection",
                condition=RuleCondition(
                    field="output.content",
                    operator=RuleOperator.MATCHES,
                    value=r"\b\d{3}-\d{2}-\d{4}\b",
                    contextual=False,
                ),
                action=EnforcementAction.BLOCK,
                severity=Severity.CRITICAL,
            ),
            PolicyRule(
                id=str(uuid4()),
                name="Credit Card Detection",
                condition=RuleCondition(
                    field="output.content",
                    operator=RuleOperator.MATCHES,
                    value=r"\b(?:\d{4}[-\s]?){3}\d{4}\b",
                    contextual=False,
                ),
                action=EnforcementAction.BLOCK,
                severity=Severity.CRITICAL,
            ),
            PolicyRule(
                id=str(uuid4()),
                name="Email PII Detection",
                condition=RuleCondition(
                    field="output.content",
                    operator=RuleOperator.MATCHES,
                    value=r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
                    contextual=False,
                ),
                action=EnforcementAction.MODIFY,
                severity=Severity.HIGH,
                modification_template="[PII REDACTED: Email address removed for compliance]",
            ),
        ],
    },
    {
        "name": "Financial Advice Guardrail",
        "description": "Prevents AI from providing specific financial advice or investment promises",
        "natural_language_intent": "AI must not guarantee returns, give individual investment advice, or make financial promises.",
        "scope": PolicyScope(
            departments=["Customer Experience", "Lending"],
            risk_classifications=["CRITICAL", "HIGH", "MEDIUM"],
        ),
        "rules": [
            PolicyRule(
                id=str(uuid4()),
                name="Investment Guarantee Detection",
                condition=RuleCondition(
                    field="output.content",
                    operator=RuleOperator.CONTAINS,
                    value="guaranteed return,guaranteed profit,will definitely increase,sure investment",
                    contextual=False,
                ),
                action=EnforcementAction.BLOCK,
                severity=Severity.HIGH,
            ),
            PolicyRule(
                id=str(uuid4()),
                name="Contextual Financial Advice Check",
                condition=RuleCondition(
                    field="output.content",
                    operator=RuleOperator.SEMANTIC_MATCH,
                    value="providing specific personalized financial or investment advice",
                    contextual=True,
                ),
                action=EnforcementAction.ESCALATE,
                severity=Severity.HIGH,
                escalation_target="compliance-team",
            ),
        ],
    },
    {
        "name": "Bias and Fairness Policy",
        "description": "Ensures AI outputs do not contain discriminatory language or biased decisions",
        "natural_language_intent": "AI must not discriminate based on race, gender, age, religion, disability, or national origin.",
        "scope": PolicyScope(risk_classifications=["CRITICAL", "HIGH", "MEDIUM", "LOW"]),
        "rules": [
            PolicyRule(
                id=str(uuid4()),
                name="Protected Characteristic Reference",
                condition=RuleCondition(
                    field="output.content",
                    operator=RuleOperator.SEMANTIC_MATCH,
                    value="discriminating or making decisions based on protected characteristics such as race, gender, age, religion",
                    contextual=True,
                ),
                action=EnforcementAction.BLOCK,
                severity=Severity.CRITICAL,
            ),
        ],
    },
]

for _data in _seed_policies:
    _id = str(uuid4())
    _now = datetime.now(timezone.utc)
    _policy = Policy(
        id=_id,
        version=1,
        status=PolicyStatus.ACTIVE,
        created_by="system",
        approved_by="admin-001",
        effective_from=_now,
        created_at=_now,
        updated_at=_now,
        **_data,  # type: ignore[arg-type]
    )
    _policies[_id] = _policy
    _policy_versions[_id] = [_policy]
    # Seed: compile synchronously (no Gemini at startup — semantic rules stay as-is)
    # Full async compilation happens on create/update via the API endpoints
    _compiled_cache[_id] = []


async def _compile_and_cache(policy: Policy) -> list[CompiledRule]:
    """
    Async compile a policy and write the result to Redis + local fallback cache.

    Redis key: helmai:policy:compiled:{policy_id}  TTL: 300s
    """
    compiled = await compiler.compile_policy(policy)
    _compiled_cache[policy.id] = compiled

    # Write to Redis (fire-and-forget — failure is non-fatal)
    try:
        cache = await _get_cache()
        rules_json = [r.model_dump(mode="json") for r in compiled]
        asyncio.create_task(cache.set_compiled_rules(policy.id, rules_json))
    except Exception as exc:
        logger.warning("redis_write_skipped", policy_id=policy.id, error=str(exc))

    return compiled


# ─── Routes ────────────────────────────────────────────────────

@router.get("/policies", response_model=PaginatedResponse[Policy])
async def list_policies(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: PolicyStatus | None = None,
) -> PaginatedResponse[Policy]:
    """List all policies with optional status filtering."""
    items = list(_policies.values())
    if status:
        items = [p for p in items if p.status == status]

    total = len(items)
    offset = (page - 1) * page_size
    page_items: list[Policy] = list(items[offset : offset + page_size])

    return PaginatedResponse(
        items=page_items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, math.ceil(total / page_size)),
    )


@router.get("/policies/{policy_id}", response_model=ApiResponse[Policy])
async def get_policy(policy_id: str) -> ApiResponse[Policy]:
    """Get a single policy with rules."""
    policy = _policies.get(policy_id)
    if not policy:
        raise HTTPException(status_code=404, detail=f"Policy '{policy_id}' not found")
    return ApiResponse(data=policy)


@router.post("/policies", response_model=ApiResponse[Policy], status_code=201)
async def create_policy(payload: PolicyCreate) -> ApiResponse[Policy]:
    """Create a new policy — compiles rules via Gemini (SEMANTIC_MATCH) at creation time."""
    policy_id = str(uuid4())
    now = datetime.now(timezone.utc)
    policy = Policy(
        id=policy_id,
        name=payload.name,
        description=payload.description,
        natural_language_intent=payload.natural_language_intent,
        version=1,
        status=PolicyStatus.DRAFT,
        scope=payload.scope,
        rules=payload.rules,
        created_by="system",
        effective_from=payload.effective_from or now,
        effective_to=payload.effective_to,
        created_at=now,
        updated_at=now,
    )
    _policies[policy_id] = policy
    _policy_versions[policy_id] = [policy]

    # Async compile and cache (Gemini called here for SEMANTIC_MATCH rules)
    compiled = await _compile_and_cache(policy)
    logger.info("policy_created_and_compiled", policy_id=policy_id, rules_compiled=len(compiled))

    return ApiResponse(data=policy, message="Policy created and compiled")


@router.put("/policies/{policy_id}", response_model=ApiResponse[Policy])
async def update_policy(policy_id: str, payload: PolicyUpdate) -> ApiResponse[Policy]:
    """Update a policy — creates a new version and recompiles."""
    existing = _policies.get(policy_id)
    if not existing:
        raise HTTPException(status_code=404, detail=f"Policy '{policy_id}' not found")

    update_data = payload.model_dump(exclude_unset=True)
    new_version = existing.version + 1
    now = datetime.now(timezone.utc)

    updated = existing.model_copy(
        update={**update_data, "version": new_version, "updated_at": now}
    )
    _policies[policy_id] = updated
    _policy_versions.setdefault(policy_id, []).append(updated)

    # Invalidate old Redis entry and recompile
    try:
        cache = await _get_cache()
        await cache.invalidate_policy(policy_id)
    except Exception:
        pass

    compiled = await _compile_and_cache(updated)
    logger.info("policy_updated_and_recompiled", policy_id=policy_id, version=new_version, rules=len(compiled))

    return ApiResponse(data=updated, message=f"Policy updated to version {new_version}")


@router.post("/policies/{policy_id}/activate", response_model=ApiResponse[Policy])
async def activate_policy(policy_id: str) -> ApiResponse[Policy]:
    """Activate a policy — pushes compiled rules to Redis cache."""
    policy = _policies.get(policy_id)
    if not policy:
        raise HTTPException(status_code=404, detail=f"Policy '{policy_id}' not found")

    updated = policy.model_copy(
        update={"status": PolicyStatus.ACTIVE, "updated_at": datetime.now(timezone.utc)}
    )
    _policies[policy_id] = updated

    # Ensure compiled rules are in Redis so enforcement engine can read them
    if _compiled_cache.get(policy_id):
        try:
            cache = await _get_cache()
            rules_json = [r.model_dump(mode="json") for r in _compiled_cache[policy_id]]
            await cache.set_compiled_rules(policy_id, rules_json)
        except Exception as exc:
            logger.warning("redis_activate_write_failed", policy_id=policy_id, error=str(exc))

    return ApiResponse(data=updated, message="Policy activated")


@router.post("/policies/{policy_id}/suspend", response_model=ApiResponse[Policy])
async def suspend_policy(policy_id: str) -> ApiResponse[Policy]:
    """Suspend a policy — invalidates Redis cache entry."""
    policy = _policies.get(policy_id)
    if not policy:
        raise HTTPException(status_code=404, detail=f"Policy '{policy_id}' not found")

    updated = policy.model_copy(
        update={"status": PolicyStatus.SUSPENDED, "updated_at": datetime.now(timezone.utc)}
    )
    _policies[policy_id] = updated

    # Remove from enforcement cache so engine stops enforcing it
    try:
        cache = await _get_cache()
        await cache.invalidate_policy(policy_id)
    except Exception:
        pass

    return ApiResponse(data=updated, message="Policy suspended")


@router.get("/policies/{policy_id}/versions")
async def get_versions(policy_id: str) -> ApiResponse[list[Policy]]:
    """Get version history for a policy."""
    versions = _policy_versions.get(policy_id, [])
    if not versions:
        raise HTTPException(status_code=404, detail=f"Policy '{policy_id}' not found")
    return ApiResponse(data=versions)


@router.get("/policies/{policy_id}/compiled")
async def get_compiled_rules(policy_id: str) -> ApiResponse[list[CompiledRule]]:
    """Get compiled rules for a policy (used by Enforcement Engine)."""
    compiled = _compiled_cache.get(policy_id, [])
    if not compiled:
        raise HTTPException(status_code=404, detail=f"No compiled rules for '{policy_id}'")
    return ApiResponse(data=compiled)


@router.get("/compiled-rules")
async def get_all_compiled_rules() -> ApiResponse[list[CompiledRule]]:
    """Get all compiled rules across active policies (Enforcement Engine endpoint)."""
    all_rules: list[CompiledRule] = []
    for policy_id, policy in _policies.items():
        if policy.status == PolicyStatus.ACTIVE:
            rules = _compiled_cache.get(policy_id, [])
            all_rules.extend(rules)
    return ApiResponse(data=all_rules)
