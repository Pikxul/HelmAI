"""
Enforcement Evaluator — the deterministic and contextual evaluation pipeline.

Architecture:
1. Load compiled rules from cache
2. Filter rules by scope (AI system, department, geography, risk)
3. Split into deterministic vs contextual rules
4. Run deterministic evaluator (fast path, no LLM)
5. Run contextual evaluator (slow path, Gemini via Vertex AI — only if needed)
6. Merge results, select strictest action
7. Generate verdict

Gemini integration:
- _evaluate_contextual() calls VertexAIClient.evaluate_policy_violation() for each
  SEMANTIC_MATCH rule. Gemini returns {violated, confidence, explanation}.
- Confidence threshold: 0.6 — below this, Gemini is uncertain and we skip the violation.
- Timeout: 700 ms with 1 retry (enforced inside VertexAIClient).
- Circuit breaker: after 3 consecutive failures the client disables itself for 30 s.
- On VertexAIUnavailableError: llm_available=False → DEGRADED verdict status.
"""

from __future__ import annotations

import asyncio
import re
import time
from datetime import datetime, timezone
from uuid import uuid4

from shared.clients.vertex_ai import VertexAIClient, VertexAIUnavailableError
from shared.config import get_settings
from shared.schemas.ai_system import EnforcementMode
from shared.schemas.enforcement import (
    EnforcementRequest,
    EnforcementVerdict,
    EvaluationPath,
    Violation,
    VerdictStatus,
)
from shared.schemas.policy import CompiledRule, EnforcementAction, Severity
from shared.utils.logger import get_logger

logger = get_logger("evaluator")

# Action priority for selecting strictest
ACTION_PRIORITY: dict[EnforcementAction, int] = {
    EnforcementAction.ALLOW: 0,
    EnforcementAction.MODIFY: 1,
    EnforcementAction.ESCALATE: 2,
    EnforcementAction.BLOCK: 3,
}

# Minimum Gemini confidence score to treat a violation as real
_CONFIDENCE_THRESHOLD = 0.6


class EnforcementEvaluator:
    """
    Core evaluation engine implementing the hybrid deterministic + contextual pipeline.

    Deterministic path: regex, keyword, threshold — p95 < 250ms target
    Contextual path: Gemini via Vertex AI — p95 < 900ms target
    """

    def __init__(self, vertex_client: VertexAIClient | None = None) -> None:
        self._vertex = vertex_client or VertexAIClient(get_settings())

    async def evaluate(
        self,
        request: EnforcementRequest,
        compiled_rules: list[CompiledRule],
        enforcement_mode: EnforcementMode = EnforcementMode.BALANCED,
    ) -> EnforcementVerdict:
        """Run the full enforcement evaluation pipeline."""
        start = time.perf_counter()

        # Step 1: Filter rules by scope
        applicable_rules = self._filter_by_scope(request, compiled_rules)

        if not applicable_rules:
            latency_ms = (time.perf_counter() - start) * 1000
            return self._create_verdict(
                request=request,
                action=EnforcementAction.ALLOW,
                violations=[],
                evaluation_path=EvaluationPath.DETERMINISTIC,
                latency_ms=latency_ms,
            )

        # Step 2: Split into deterministic and contextual
        deterministic_rules = [r for r in applicable_rules if not self._requires_llm(r)]
        contextual_rules = [r for r in applicable_rules if self._requires_llm(r)]

        # Step 3: Evaluate deterministic rules (fast path)
        violations: list[Violation] = []
        violations.extend(self._evaluate_deterministic(request, deterministic_rules))

        # Step 4: Evaluate contextual rules via Gemini (slow path)
        contextual_violations: list[Violation] = []
        llm_available = True

        if contextual_rules:
            try:
                contextual_violations = await self._evaluate_contextual(request, contextual_rules)
                violations.extend(contextual_violations)
            except VertexAIUnavailableError as exc:
                llm_available = False
                logger.warning(
                    "contextual_evaluation_skipped",
                    reason=str(exc),
                    request_id=request.request_id,
                )

        # Determine evaluation path
        if contextual_rules and contextual_violations:
            eval_path = EvaluationPath.HYBRID if deterministic_rules else EvaluationPath.CONTEXTUAL
        else:
            eval_path = EvaluationPath.DETERMINISTIC

        # Step 5: Select strictest action
        action = self._select_strictest_action(violations)

        # Step 6: Apply enforcement mode
        verdict_status = VerdictStatus.NORMAL
        if not llm_available and contextual_rules:
            verdict_status = VerdictStatus.DEGRADED
            if enforcement_mode == EnforcementMode.BALANCED:
                # In balanced mode, escalate rather than block when LLM couldn't evaluate
                if action == EnforcementAction.BLOCK:
                    action = EnforcementAction.ESCALATE

        if enforcement_mode == EnforcementMode.OBSERVE:
            # OBSERVE mode: log everything but never enforce
            action = EnforcementAction.ALLOW

        # Step 7: Generate modified output if needed
        modified_output = None
        if action == EnforcementAction.MODIFY:
            modified_output = self._apply_modifications(
                request.output.content, violations, applicable_rules
            )

        latency_ms = (time.perf_counter() - start) * 1000

        logger.info(
            "enforcement_evaluated",
            request_id=request.request_id,
            ai_system_id=request.ai_system_id,
            action=action.value,
            violations=len(violations),
            evaluation_path=eval_path.value,
            enforcement_mode=enforcement_mode.value,
            llm_available=llm_available,
            latency_ms=round(float(latency_ms), 2),
        )

        return self._create_verdict(
            request=request,
            action=action,
            violations=violations,
            evaluation_path=eval_path,
            latency_ms=latency_ms,
            modified_output=modified_output,
            verdict_status=verdict_status,
        )

    def _filter_by_scope(
        self, request: EnforcementRequest, rules: list[CompiledRule]
    ) -> list[CompiledRule]:
        """Filter rules to those applicable to this request's context."""
        applicable: list[CompiledRule] = []
        for rule in rules:
            scope = rule.scope
            if scope.ai_system_ids and request.ai_system_id not in scope.ai_system_ids:
                continue
            if scope.departments and request.context.department not in scope.departments:
                continue
            if scope.geographies and request.context.geography not in scope.geographies:
                continue
            applicable.append(rule)
        return applicable

    def _requires_llm(self, rule: CompiledRule) -> bool:
        """Check if any condition in the rule requires LLM evaluation."""
        return any(c.requires_llm for c in rule.conditions)

    def _evaluate_deterministic(
        self, request: EnforcementRequest, rules: list[CompiledRule]
    ) -> list[Violation]:
        """Evaluate rules using deterministic logic — regex, keywords, thresholds."""
        violations: list[Violation] = []
        content = request.output.content.lower()

        for rule in rules:
            for condition in rule.conditions:
                violated = False

                if condition.operator == "CONTAINS" and condition.keywords:
                    violated = any(kw in content for kw in condition.keywords)

                elif condition.operator == "NOT_CONTAINS" and condition.keywords:
                    violated = not any(kw in content for kw in condition.keywords)

                elif condition.operator == "MATCHES" and condition.regex_pattern:
                    try:
                        violated = bool(re.search(condition.regex_pattern, request.output.content))
                    except re.error:
                        pass

                elif condition.operator == "EXCEEDS_THRESHOLD" and condition.threshold is not None:
                    try:
                        val = float(condition.value)
                        violated = val > condition.threshold
                    except (ValueError, TypeError):
                        pass

                elif condition.operator == "BELOW_THRESHOLD" and condition.threshold is not None:
                    try:
                        val = float(condition.value)
                        violated = val < condition.threshold
                    except (ValueError, TypeError):
                        pass

                if violated:
                    violations.append(
                        Violation(
                            rule_id=rule.rule_id,
                            policy_id=rule.policy_id,
                            policy_name=rule.policy_name,
                            rule_name=rule.name,
                            severity=rule.severity,
                            explanation=(
                                f"Deterministic rule '{rule.name}' triggered: "
                                f"{condition.operator} condition matched on '{condition.field}'"
                            ),
                            confidence=1.0,
                            rule_action=rule.action,
                        )
                    )
        return violations

    async def _evaluate_contextual(
        self, request: EnforcementRequest, rules: list[CompiledRule]
    ) -> list[Violation]:
        """
        Evaluate SEMANTIC_MATCH rules via Gemini (Vertex AI).

        Each rule with requires_llm=True is sent to Gemini as a structured evaluation
        prompt. Gemini returns {violated, confidence, explanation}.

        Violations below the confidence threshold (_CONFIDENCE_THRESHOLD = 0.6)
        are discarded — Gemini was uncertain.

        VertexAIUnavailableError propagates to the caller (evaluate()) which
        sets verdict_status=DEGRADED and escalates instead of blocking.
        """
        tasks = [
            self._evaluate_single_rule_contextual(request, rule)
            for rule in rules
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        violations: list[Violation] = []
        for result in results:
            if isinstance(result, VertexAIUnavailableError):
                raise result   # propagate to trigger DEGRADED mode
            if isinstance(result, Exception):
                logger.warning("contextual_rule_error", error=str(result))
                continue
            if result is not None:
                violations.append(result)
        return violations

    async def _evaluate_single_rule_contextual(
        self,
        request: EnforcementRequest,
        rule: CompiledRule,
    ) -> Violation | None:
        """Ask Gemini whether one rule is violated. Returns None if confident=no-violation."""
        for condition in rule.conditions:
            if not condition.requires_llm:
                continue

            verdict = await self._vertex.evaluate_policy_violation(
                content=request.output.content,
                policy_rule=str(condition.value),
                policy_name=rule.policy_name,
            )

            if verdict.violated and verdict.confidence >= _CONFIDENCE_THRESHOLD:
                return Violation(
                    rule_id=rule.rule_id,
                    policy_id=rule.policy_id,
                    policy_name=rule.policy_name,
                    rule_name=rule.name,
                    severity=rule.severity,
                    explanation=verdict.explanation,
                    confidence=verdict.confidence,
                    rule_action=rule.action,
                )
        return None

    def _select_strictest_action(self, violations: list[Violation]) -> EnforcementAction:
        """Select the strictest enforcement action from all violations."""
        if not violations:
            return EnforcementAction.ALLOW

        strictest = EnforcementAction.ALLOW
        for violation in violations:
            action = violation.rule_action or EnforcementAction.ALLOW
            if ACTION_PRIORITY.get(action, 0) > ACTION_PRIORITY.get(strictest, 0):
                strictest = action

        return strictest

    def _apply_modifications(
        self, content: str, violations: list[Violation], rules: list[CompiledRule]
    ) -> str:
        """Apply modification templates to the output."""
        modified = content
        for violation in violations:
            for rule in rules:
                if rule.rule_id == violation.rule_id and rule.modification_template:
                    for condition in rule.conditions:
                        if condition.regex_pattern:
                            try:
                                modified = re.sub(
                                    condition.regex_pattern,
                                    rule.modification_template,
                                    modified,
                                )
                            except re.error:
                                pass
        return modified

    def _create_verdict(
        self,
        request: EnforcementRequest,
        action: EnforcementAction,
        violations: list[Violation],
        evaluation_path: EvaluationPath,
        latency_ms: float,
        modified_output: str | None = None,
        verdict_status: VerdictStatus = VerdictStatus.NORMAL,
    ) -> EnforcementVerdict:
        """Create the final enforcement verdict."""
        return EnforcementVerdict(
            verdict_id=str(uuid4()),
            request_id=request.request_id,
            ai_system_id=request.ai_system_id,
            action=action,
            original_output=request.output.content,
            modified_output=modified_output,
            violations=violations,
            evaluation_path=evaluation_path,
            verdict_status=verdict_status,
            latency_ms=round(float(latency_ms), 2),
            timestamp=datetime.now(timezone.utc),
        )
