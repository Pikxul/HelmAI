"""
Policy Compiler — transforms natural language policy into compiled rule trees.

Flow: Natural Language → Structured DSL → Compiled Rule Tree → Redis Cache

LLM (Vertex AI / Gemini 1.5 Pro) runs ONLY at compile time, never per-request.

For SEMANTIC_MATCH / contextual=True conditions:
  1. _expand_semantic_condition() sends the policy text to Gemini Pro at compile time.
  2. Gemini returns {keywords: [...], regex_patterns: [...]}.
  3. The compiled condition stores these deterministically — requires_llm=False.
  4. Per-request evaluation is fully deterministic. No LLM cost on the hot path.

For CONTAINS / MATCHES / THRESHOLD conditions:
  Purely deterministic compilation (no LLM involved).
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from shared.clients.vertex_ai import VertexAIClient, VertexAIUnavailableError
from shared.config import get_settings
from shared.schemas.policy import (
    CompiledCondition,
    CompiledRule,
    EnforcementAction,
    Policy,
    PolicyRule,
    Severity,
)
from shared.utils.logger import get_logger

logger = get_logger("policy_compiler")


class PolicyCompiler:
    """
    Compiles PolicyRules into optimized CompiledRules for the Enforcement Engine.

    Semantic/contextual rules invoke Vertex AI (Gemini 1.5 Pro) at compile time
    to generate deterministic evaluation patterns (keywords, regex).
    The resulting CompiledCondition has requires_llm=False — per-request evaluation
    is fully deterministic regardless of the original policy type.
    """

    def __init__(self, vertex_client: VertexAIClient | None = None) -> None:
        self._vertex = vertex_client or VertexAIClient(get_settings())

    async def compile_policy(self, policy: Policy) -> list[CompiledRule]:
        """Compile all rules in a policy into CompiledRules."""
        compiled: list[CompiledRule] = []
        for rule in policy.rules:
            if not rule.enabled:
                continue
            compiled_rule = await self._compile_rule(rule, policy)
            compiled.append(compiled_rule)
            logger.info(
                "rule_compiled",
                rule_id=rule.id,
                policy_id=policy.id,
                requires_llm=compiled_rule.conditions[0].requires_llm
                if compiled_rule.conditions
                else False,
            )
        return compiled

    async def _compile_rule(self, rule: PolicyRule, policy: Policy) -> CompiledRule:
        """Compile a single rule into its optimized form."""
        condition = await self._compile_condition(rule)
        return CompiledRule(
            rule_id=rule.id,
            policy_id=policy.id,
            policy_name=policy.name,
            name=rule.name,
            conditions=[condition],
            action=rule.action,
            severity=rule.severity,
            modification_template=rule.modification_template,
            escalation_target=rule.escalation_target,
            scope=policy.scope,
            compiled_at=datetime.now(timezone.utc),
            version=policy.version,
        )

    async def _compile_condition(self, rule: PolicyRule) -> CompiledCondition:
        """Compile a rule condition into an optimized evaluation condition."""
        cond = rule.condition
        is_semantic = cond.contextual or cond.operator.value == "SEMANTIC_MATCH"

        # ── Semantic / contextual rules: expand via Gemini at compile time ──
        if is_semantic and isinstance(cond.value, str):
            try:
                expanded = await self._expand_semantic_condition(
                    policy_text=cond.value,
                    rule_name=rule.name,
                )
                # Result is deterministic — requires_llm=False
                return CompiledCondition(
                    field=cond.field,
                    operator="CONTAINS",            # deterministic after expansion
                    value=cond.value,
                    keywords=expanded.keywords,
                    regex_pattern=expanded.primary_regex,
                    requires_llm=False,             # ← key: no LLM per request
                )
            except VertexAIUnavailableError:
                # Graceful fallback: keep as requires_llm=True so enforcement engine
                # evaluates it contextually at runtime instead of silently skipping it.
                logger.warning(
                    "semantic_expansion_failed_fallback",
                    rule_name=rule.name,
                    note="will be evaluated contextually at runtime",
                )
                return CompiledCondition(
                    field=cond.field,
                    operator=cond.operator.value,
                    value=cond.value,
                    requires_llm=True,
                )

        # ── Deterministic rules ──────────────────────────────────────────────
        compiled = CompiledCondition(
            field=cond.field,
            operator=cond.operator.value,
            value=cond.value,
            requires_llm=False,
        )

        if cond.operator.value == "MATCHES" and isinstance(cond.value, str):
            try:
                re.compile(cond.value)
                compiled.regex_pattern = cond.value
            except re.error:
                logger.warning("invalid_regex", pattern=cond.value, rule_id=rule.id)

        if cond.operator.value in ("CONTAINS", "NOT_CONTAINS") and isinstance(cond.value, str):
            compiled.keywords = [kw.strip().lower() for kw in cond.value.split(",")]

        if cond.operator.value in ("EXCEEDS_THRESHOLD", "BELOW_THRESHOLD"):
            try:
                compiled.threshold = float(cond.value)
            except (ValueError, TypeError):
                logger.warning("invalid_threshold", value=cond.value, rule_id=rule.id)

        return compiled

    async def _expand_semantic_condition(
        self, policy_text: str, rule_name: str
    ) -> "SemanticExpansion":  # noqa: F821
        """
        Call Gemini Pro once at compile time to expand a semantic rule into
        deterministic patterns (keywords + optional regex).

        Raises VertexAIUnavailableError if Gemini is down — caller handles graceful fallback.
        """
        from shared.clients.vertex_ai import SemanticExpansion
        expansion = await self._vertex.expand_semantic_condition(
            policy_text=policy_text,
            rule_name=rule_name,
        )
        logger.info(
            "semantic_expansion_complete",
            rule_name=rule_name,
            keywords_count=len(expansion.keywords),
            has_regex=bool(expansion.regex_patterns),
        )
        return expansion
