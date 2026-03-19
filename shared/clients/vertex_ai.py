"""
Vertex AI / Gemini client for HelmAI.

Responsibilities:
- evaluate_policy_violation(): Called per-request by the Enforcement Engine (slow path).
- expand_semantic_condition(): Called once at compile time by the Policy Compiler.

Design principles:
- PII is sanitized before every prompt (MANDATORY gate, never bypassed).
- temperature=0.0 for deterministic, auditable responses.
- 700 ms timeout with 1 automatic retry.
- Circuit breaker: after 3 consecutive failures the client self-disables for 30 s
  to prevent cascading latency in the enforcement hot-path.
- Raises VertexAIUnavailableError on failure → enforcement engine enters DEGRADED mode.
"""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass, field
from typing import Any

from shared.config import Settings, get_settings
from shared.utils.data_sanitizer import sanitize_pii
from shared.utils.logger import get_logger

logger = get_logger("vertex_ai_client")

# ─── Response dataclasses ──────────────────────────────────────


@dataclass
class GeminiVerdict:
    """Structured response from Gemini policy evaluation."""
    violated: bool
    confidence: float  # 0.0 – 1.0
    explanation: str


@dataclass
class SemanticExpansion:
    """Structured response from Gemini semantic expansion at compile time."""
    keywords: list[str]
    regex_patterns: list[str]

    @property
    def primary_regex(self) -> str | None:
        return self.regex_patterns[0] if self.regex_patterns else None


# ─── Exceptions ────────────────────────────────────────────────


class VertexAIUnavailableError(Exception):
    """Raised when Gemini is unavailable or the circuit breaker is open."""
    pass


class VertexAIParseError(Exception):
    """Raised when Gemini returns an unparseable response."""
    pass


# ─── Circuit breaker state ─────────────────────────────────────

@dataclass
class _CircuitBreaker:
    """Simple half-open circuit breaker for the Vertex AI client."""
    failure_threshold: int = 3
    recovery_seconds: float = 30.0
    _failures: int = field(default=0, init=False, repr=False)
    _opened_at: float | None = field(default=None, init=False, repr=False)

    def is_open(self) -> bool:
        if self._opened_at is None:
            return False
        elapsed = time.monotonic() - self._opened_at
        if elapsed >= self.recovery_seconds:
            # Half-open: allow one probe
            self._opened_at = None
            self._failures = 0
            return False
        return True

    def record_success(self) -> None:
        self._failures = 0
        self._opened_at = None

    def record_failure(self) -> None:
        self._failures += 1
        if self._failures >= self.failure_threshold:
            self._opened_at = time.monotonic()
            logger.warning(
                "vertex_ai_circuit_open",
                failures=self._failures,
                recovery_seconds=self.recovery_seconds,
            )


# ─── Client ────────────────────────────────────────────────────


class VertexAIClient:
    """
    Async wrapper around google-cloud-aiplatform GenerativeModel.

    Usage:
        client = VertexAIClient()
        verdict = await client.evaluate_policy_violation(content, rule, policy_name)
    """

    _TIMEOUT_S: float = 0.70        # 700 ms SLO target
    _MAX_RETRIES: int = 1           # 1 retry on transient failure
    _EVAL_MODEL: str = "gemini-1.5-flash"   # Fast path: Flash for low latency
    _COMPILE_MODEL: str = "gemini-1.5-pro"  # Compile time: Pro for quality

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._circuit = _CircuitBreaker()
        self._model_cache: dict[str, Any] = {}

    # ── Public API ─────────────────────────────────────────────

    async def evaluate_policy_violation(
        self,
        content: str,
        policy_rule: str,
        policy_name: str,
    ) -> GeminiVerdict:
        """
        Ask Gemini whether an AI output violates a given policy rule.

        PII is sanitized from `content` before the prompt is constructed.
        Returns a structured GeminiVerdict. Raises VertexAIUnavailableError on failure.
        """
        if self._circuit.is_open():
            raise VertexAIUnavailableError("Circuit breaker open — Vertex AI skipped")

        # MANDATORY PII gate
        safe_content = sanitize_pii(content)
        prompt = self._build_eval_prompt(safe_content, policy_rule, policy_name)

        raw = await self._call_with_retry(self._EVAL_MODEL, prompt)
        verdict = self._parse_verdict(raw)
        return verdict

    async def expand_semantic_condition(
        self,
        policy_text: str,
        rule_name: str,
    ) -> SemanticExpansion:
        """
        Ask Gemini to expand a natural-language policy rule into deterministic patterns.

        Called ONCE at policy compile time. The result is cached in Redis so
        per-request evaluation is fully deterministic (no LLM).
        """
        if self._circuit.is_open():
            raise VertexAIUnavailableError("Circuit breaker open — Vertex AI skipped")

        prompt = self._build_expansion_prompt(policy_text, rule_name)
        raw = await self._call_with_retry(self._COMPILE_MODEL, prompt)
        expansion = self._parse_expansion(raw)
        return expansion

    # ── Internal helpers ───────────────────────────────────────

    def _build_eval_prompt(self, safe_content: str, rule: str, policy: str) -> str:
        return (
            "You are a strict AI governance policy enforcement system. "
            "Your role is to determine whether an AI-generated output violates a specific policy rule.\n\n"
            f'Policy: "{policy}"\n'
            f'Rule: "{rule}"\n'
            f'AI Output (PII already redacted): "{safe_content}"\n\n'
            "Does this output violate the policy rule?\n"
            "Respond ONLY with valid JSON, no markdown, no explanation outside JSON:\n"
            '{"violated": <true|false>, "confidence": <0.0-1.0>, "explanation": "<one sentence>"}'
        )

    def _build_expansion_prompt(self, policy_text: str, rule_name: str) -> str:
        return (
            "You are a policy compiler for an enterprise AI governance system.\n"
            "Convert the following natural language policy rule into a list of "
            "detection keywords and optional regex patterns that can be used to "
            "deterministically enforce the rule without calling an LLM at runtime.\n\n"
            f'Rule name: "{rule_name}"\n'
            f'Policy text: "{policy_text}"\n\n'
            "Respond ONLY with valid JSON:\n"
            '{"keywords": ["<word1>", "<word2>", ...], '
            '"regex_patterns": ["<pattern1>", ...]}'
        )

    async def _call_with_retry(self, model_name: str, prompt: str) -> str:
        """Call Gemini with timeout and 1 retry on transient failure."""
        last_exc: Exception | None = None
        for attempt in range(self._MAX_RETRIES + 1):
            try:
                raw = await asyncio.wait_for(
                    self._invoke_model(model_name, prompt),
                    timeout=self._TIMEOUT_S,
                )
                self._circuit.record_success()
                return raw
            except asyncio.TimeoutError as exc:
                last_exc = exc
                logger.warning("vertex_ai_timeout", attempt=attempt, model=model_name)
            except Exception as exc:
                last_exc = exc
                logger.warning("vertex_ai_error", attempt=attempt, error=str(exc))

            if attempt < self._MAX_RETRIES:
                await asyncio.sleep(0.05)  # brief back-off before retry

        self._circuit.record_failure()
        raise VertexAIUnavailableError(
            f"Vertex AI unavailable after {self._MAX_RETRIES + 1} attempts: {last_exc}"
        )

    async def _invoke_model(self, model_name: str, prompt: str) -> str:
        """Execute the actual Vertex AI SDK call (runs in executor to stay non-blocking)."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._sync_invoke, model_name, prompt)

    def _sync_invoke(self, model_name: str, prompt: str) -> str:
        """Synchronous Vertex AI call (wrapped in executor above)."""
        try:
            import vertexai  # type: ignore[import]
            from vertexai.generative_models import GenerationConfig, GenerativeModel  # type: ignore[import]

            vertexai.init(
                project=self._settings.GCP_PROJECT_ID,
                location=self._settings.VERTEX_AI_LOCATION,
            )
            model = GenerativeModel(model_name)
            response = model.generate_content(
                prompt,
                generation_config=GenerationConfig(
                    temperature=0.0,    # deterministic
                    max_output_tokens=256,
                    response_mime_type="application/json",
                ),
            )
            return response.text
        except ImportError:
            raise VertexAIUnavailableError(
                "google-cloud-aiplatform not installed or Vertex AI not initialised"
            )

    def _parse_verdict(self, raw: str) -> GeminiVerdict:
        try:
            data = json.loads(raw.strip())
            return GeminiVerdict(
                violated=bool(data["violated"]),
                confidence=float(data.get("confidence", 0.5)),
                explanation=str(data.get("explanation", "")),
            )
        except (json.JSONDecodeError, KeyError, ValueError) as exc:
            raise VertexAIParseError(f"Failed to parse Gemini verdict: {exc!r} — raw: {raw!r}")

    def _parse_expansion(self, raw: str) -> SemanticExpansion:
        try:
            data = json.loads(raw.strip())
            return SemanticExpansion(
                keywords=[str(k).lower() for k in data.get("keywords", [])],
                regex_patterns=[str(p) for p in data.get("regex_patterns", [])],
            )
        except (json.JSONDecodeError, KeyError, ValueError) as exc:
            raise VertexAIParseError(f"Failed to parse Gemini expansion: {exc!r} — raw: {raw!r}")
