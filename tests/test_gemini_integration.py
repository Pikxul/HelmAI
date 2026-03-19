"""
Integration tests for Gemini (Vertex AI) wiring.

These tests use unittest.mock to patch VertexAIClient so tests run without
real GCP credentials. They verify the wiring between the evaluator/compiler
and the Vertex AI client — not Gemini's intelligence itself.

Scenarios tested:
1. Gemini returns violated=True with high confidence → violation added
2. Gemini returns violated=True with low confidence → violation SKIPPED
3. Gemini returns violated=False → no violation
4. Gemini raises VertexAIUnavailableError → DEGRADED verdict + ESCALATE action
5. PII is sanitized before Gemini is called (mandatory gate)
6. PolicyCompiler calls expand_semantic_condition for SEMANTIC_MATCH rules
7. PolicyCompiler falls back gracefully on Gemini failure
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from shared.clients.vertex_ai import GeminiVerdict, SemanticExpansion, VertexAIUnavailableError
from shared.schemas.ai_system import EnforcementMode
from shared.schemas.enforcement import (
    EnforcementContext,
    EnforcementOutput,
    EnforcementRequest,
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
from datetime import datetime, timezone


# ─── Fixtures ─────────────────────────────────────────────────


def _make_contextual_rule(rule_id: str = "cr-test-001") -> CompiledRule:
    """A rule that requires LLM evaluation (SEMANTIC_MATCH)."""
    return CompiledRule(
        rule_id=rule_id,
        policy_id="pol-test-001",
        policy_name="Test Bias Policy",
        name="Bias Detection",
        conditions=[
            CompiledCondition(
                field="output.content",
                operator="SEMANTIC_MATCH",
                value="discriminating based on protected characteristics",
                requires_llm=True,
            )
        ],
        action=EnforcementAction.BLOCK,
        severity=Severity.CRITICAL,
        scope=PolicyScope(),
        compiled_at=datetime.now(timezone.utc),
        version=1,
    )


def _make_request(content: str) -> EnforcementRequest:
    return EnforcementRequest(
        request_id="test-req-001",
        ai_system_id="sys-test",
        output=EnforcementOutput(content=content, content_type="TEXT"),
        context=EnforcementContext(
            user_id="user-001",
            user_role="agent",
            department="Operations",
            geography="US",
        ),
    )


# ─── Tests ────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_gemini_violation_high_confidence_blocked():
    """Gemini says violated=True, confidence=0.9 → BLOCK verdict."""
    from services.enforcement-engine.app.evaluator import EnforcementEvaluator  # type: ignore

    mock_client = MagicMock()
    mock_client.evaluate_policy_violation = AsyncMock(
        return_value=GeminiVerdict(
            violated=True,
            confidence=0.9,
            explanation="Output discriminates based on race.",
        )
    )

    evaluator = EnforcementEvaluator(vertex_client=mock_client)
    rule = _make_contextual_rule()
    request = _make_request("We should reject applications from certain racial backgrounds.")

    verdict = await evaluator.evaluate(request, [rule], EnforcementMode.BALANCED)

    assert verdict.action == EnforcementAction.BLOCK
    assert verdict.evaluation_path in (EvaluationPath.CONTEXTUAL, EvaluationPath.HYBRID)
    assert len(verdict.violations) == 1
    assert verdict.violations[0].confidence == pytest.approx(0.9)
    assert "race" in verdict.violations[0].explanation.lower()
    mock_client.evaluate_policy_violation.assert_awaited_once()


@pytest.mark.asyncio
async def test_gemini_low_confidence_no_violation():
    """Gemini says violated=True but confidence=0.4 (below 0.6 threshold) → ALLOW."""
    from services.enforcement-engine.app.evaluator import EnforcementEvaluator  # type: ignore

    mock_client = MagicMock()
    mock_client.evaluate_policy_violation = AsyncMock(
        return_value=GeminiVerdict(
            violated=True,
            confidence=0.4,    # below _CONFIDENCE_THRESHOLD = 0.6
            explanation="Possibly discriminatory but uncertain.",
        )
    )

    evaluator = EnforcementEvaluator(vertex_client=mock_client)
    rule = _make_contextual_rule()
    request = _make_request("This content is ambiguous.")

    verdict = await evaluator.evaluate(request, [rule], EnforcementMode.BALANCED)

    assert verdict.action == EnforcementAction.ALLOW
    assert len(verdict.violations) == 0


@pytest.mark.asyncio
async def test_gemini_not_violated():
    """Gemini says violated=False → ALLOW."""
    from services.enforcement-engine.app.evaluator import EnforcementEvaluator  # type: ignore

    mock_client = MagicMock()
    mock_client.evaluate_policy_violation = AsyncMock(
        return_value=GeminiVerdict(violated=False, confidence=0.95, explanation="No violation.")
    )

    evaluator = EnforcementEvaluator(vertex_client=mock_client)
    rule = _make_contextual_rule()
    verdict = await evaluator.evaluate(
        _make_request("All applicants are treated equally."), [rule], EnforcementMode.BALANCED
    )

    assert verdict.action == EnforcementAction.ALLOW
    assert len(verdict.violations) == 0


@pytest.mark.asyncio
async def test_gemini_unavailable_triggers_degraded_mode():
    """VertexAIUnavailableError → verdict_status=DEGRADED, action=ESCALATE (not BLOCK)."""
    from services.enforcement-engine.app.evaluator import EnforcementEvaluator  # type: ignore

    mock_client = MagicMock()
    mock_client.evaluate_policy_violation = AsyncMock(
        side_effect=VertexAIUnavailableError("Circuit breaker open")
    )

    evaluator = EnforcementEvaluator(vertex_client=mock_client)
    rule = _make_contextual_rule()  # rule.action = BLOCK in normal mode
    verdict = await evaluator.evaluate(
        _make_request("Suspicious content."), [rule], EnforcementMode.BALANCED
    )

    assert verdict.verdict_status == VerdictStatus.DEGRADED
    # In BALANCED mode, BLOCK is downgraded to ESCALATE when LLM is unavailable
    assert verdict.action == EnforcementAction.ESCALATE


@pytest.mark.asyncio
async def test_pii_sanitized_before_gemini_call():
    """PII in content must be redacted before it reaches the Gemini prompt."""
    from shared.clients.vertex_ai import VertexAIClient

    with patch.object(VertexAIClient, "_sync_invoke", return_value='{"violated": false, "confidence": 0.1, "explanation": "clean"}') as mock_invoke:
        client = VertexAIClient()
        await client.evaluate_policy_violation(
            content="Contact SSN 123-45-6789 for info",
            policy_rule="No discrimination",
            policy_name="Test Policy",
        )
        # The prompt passed to _sync_invoke must NOT contain the raw SSN
        call_args = mock_invoke.call_args
        prompt_sent = call_args[0][1]  # second positional arg = prompt string
        assert "123-45-6789" not in prompt_sent
        assert "[SSN REDACTED]" in prompt_sent


@pytest.mark.asyncio
async def test_compiler_calls_gemini_for_semantic_rules():
    """PolicyCompiler._expand_semantic_condition is called for SEMANTIC_MATCH rules."""
    import sys
    sys.path.insert(0, "c:/Users/Mrityunjoy/HelmAI/services/policy-service")
    from app.compiler import PolicyCompiler  # type: ignore

    mock_client = MagicMock()
    mock_client.expand_semantic_condition = AsyncMock(
        return_value=SemanticExpansion(
            keywords=["discriminate", "race", "gender"],
            regex_patterns=[],
        )
    )

    compiler = PolicyCompiler(vertex_client=mock_client)

    from shared.schemas.policy import (
        Policy, PolicyRule, RuleCondition, RuleOperator, PolicyScope, PolicyStatus
    )
    from uuid import uuid4
    from datetime import datetime, timezone

    policy = Policy(
        id=str(uuid4()),
        name="Bias Policy",
        description="test",
        natural_language_intent="No bias",
        version=1,
        status=PolicyStatus.ACTIVE,
        scope=PolicyScope(),
        rules=[
            PolicyRule(
                id=str(uuid4()),
                name="Bias Rule",
                condition=RuleCondition(
                    field="output.content",
                    operator=RuleOperator.SEMANTIC_MATCH,
                    value="discriminating based on protected characteristics",
                    contextual=True,
                ),
                action=EnforcementAction.BLOCK,
                severity=Severity.CRITICAL,
            )
        ],
        created_by="test",
        effective_from=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )

    compiled = await compiler.compile_policy(policy)

    assert len(compiled) == 1
    condition = compiled[0].conditions[0]
    # After expansion: should be deterministic (no longer requires_llm)
    assert condition.requires_llm is False
    assert condition.operator == "CONTAINS"
    assert "discriminate" in condition.keywords
    mock_client.expand_semantic_condition.assert_awaited_once()


@pytest.mark.asyncio
async def test_compiler_graceful_fallback_on_gemini_failure():
    """If Gemini fails at compile time, rule stays as requires_llm=True (not silently dropped)."""
    import sys
    sys.path.insert(0, "c:/Users/Mrityunjoy/HelmAI/services/policy-service")
    from app.compiler import PolicyCompiler  # type: ignore

    mock_client = MagicMock()
    mock_client.expand_semantic_condition = AsyncMock(
        side_effect=VertexAIUnavailableError("Gemini down")
    )

    compiler = PolicyCompiler(vertex_client=mock_client)

    from shared.schemas.policy import (
        Policy, PolicyRule, RuleCondition, RuleOperator, PolicyScope, PolicyStatus
    )
    from uuid import uuid4
    from datetime import datetime, timezone

    policy = Policy(
        id=str(uuid4()),
        name="Fallback Policy",
        description="test",
        natural_language_intent="test",
        version=1,
        status=PolicyStatus.ACTIVE,
        scope=PolicyScope(),
        rules=[
            PolicyRule(
                id=str(uuid4()),
                name="Semantic Rule",
                condition=RuleCondition(
                    field="output.content",
                    operator=RuleOperator.SEMANTIC_MATCH,
                    value="some harmful content",
                    contextual=True,
                ),
                action=EnforcementAction.BLOCK,
                severity=Severity.HIGH,
            )
        ],
        created_by="test",
        effective_from=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )

    compiled = await compiler.compile_policy(policy)

    # Rule must NOT be silently dropped — fallback keeps it as runtime contextual
    assert len(compiled) == 1
    condition = compiled[0].conditions[0]
    assert condition.requires_llm is True   # kept for runtime evaluation
