"""
Redis client for HelmAI policy cache and rate limiting.

Key naming convention:
    helmai:policy:compiled:{policy_id}      → list[CompiledRule] JSON for a policy
    helmai:policy:index:{ai_system_id}      → set of policy_ids scoped to that system
    helmai:ratelimit:{service}:{client_ip}  → sliding window request count
    helmai:risk:{ai_system_id}              → cached risk score

Design:
- All keys are namespaced under "helmai:" to avoid collisions.
- Version is embedded in CompiledRule objects (not in the key) — invalidation is
  prefer explicit (delete key) over TTL-only to avoid serving stale compiled rules.
- Graceful degradation: every public method catches RedisError and returns None /
  False rather than surfacing infrastructure failures to callers.
"""

from __future__ import annotations

import json
from typing import Any

from shared.config import Settings, get_settings
from shared.utils.logger import get_logger

logger = get_logger("redis_client")

# ─── Key builders ─────────────────────────────────────────────

_NS = "helmai"


def _key_compiled(policy_id: str) -> str:
    return f"{_NS}:policy:compiled:{policy_id}"


def _key_policy_index(ai_system_id: str) -> str:
    return f"{_NS}:policy:index:{ai_system_id}"


def _key_ratelimit(service: str, client_id: str) -> str:
    return f"{_NS}:ratelimit:{service}:{client_id}"


def _key_risk(ai_system_id: str) -> str:
    return f"{_NS}:risk:{ai_system_id}"


# ─── Client ───────────────────────────────────────────────────


class PolicyCacheClient:
    """
    Async Redis client for compiled policy rules and rate limiting.

    Usage:
        client = PolicyCacheClient()
        await client.connect()
        rules = await client.get_compiled_rules(policy_id)
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._redis: Any = None  # redis.asyncio.Redis — imported lazily

    async def connect(self) -> None:
        """Open connection pool. Call once at service startup."""
        try:
            import redis.asyncio as aioredis  # type: ignore[import]
            self._redis = await aioredis.from_url(
                self._settings.REDIS_URL,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=1,
                max_connections=20,
            )
            await self._redis.ping()
            logger.info("redis_connected", url=self._settings.REDIS_URL)
        except Exception as exc:
            logger.warning("redis_connect_failed", error=str(exc))
            self._redis = None  # graceful degradation — callers get cache misses

    async def close(self) -> None:
        """Close the connection pool on service shutdown."""
        if self._redis is not None:
            try:
                await self._redis.aclose()
            except Exception:
                pass

    # ── Compiled rule cache ────────────────────────────────────

    async def get_compiled_rules(self, policy_id: str) -> list[dict] | None:
        """
        Return cached compiled rules for a policy, or None on cache miss / unavailability.

        Returns raw dicts — callers deserialise into CompiledRule via Pydantic.
        """
        if self._redis is None:
            return None
        try:
            raw = await self._redis.get(_key_compiled(policy_id))
            if raw is None:
                return None
            return json.loads(raw)  # type: ignore[no-any-return]
        except Exception as exc:
            logger.warning("redis_get_failed", key=_key_compiled(policy_id), error=str(exc))
            return None

    async def set_compiled_rules(
        self,
        policy_id: str,
        rules: list[dict],
        ttl: int | None = None,
    ) -> bool:
        """
        Store compiled rules for a policy.

        Args:
            policy_id: The policy whose compiled rules are being cached.
            rules: List of CompiledRule dicts (use model.model_dump(mode='json')).
            ttl: TTL in seconds — defaults to REDIS_POLICY_CACHE_TTL from settings.

        Returns True on success, False on any Redis error.
        """
        if self._redis is None:
            return False
        ttl = ttl or self._settings.REDIS_POLICY_CACHE_TTL
        try:
            await self._redis.setex(
                _key_compiled(policy_id),
                ttl,
                json.dumps(rules),
            )
            logger.info("redis_compiled_rules_cached", policy_id=policy_id, ttl=ttl)
            return True
        except Exception as exc:
            logger.warning("redis_set_failed", key=_key_compiled(policy_id), error=str(exc))
            return False

    async def invalidate_policy(self, policy_id: str) -> bool:
        """Explicitly remove compiled rules for a policy (e.g. on policy update)."""
        if self._redis is None:
            return False
        try:
            await self._redis.delete(_key_compiled(policy_id))
            logger.info("redis_policy_invalidated", policy_id=policy_id)
            return True
        except Exception as exc:
            logger.warning("redis_delete_failed", key=_key_compiled(policy_id), error=str(exc))
            return False

    # ── Policy index (ai_system → policy_ids) ─────────────────

    async def add_policy_to_system(self, ai_system_id: str, policy_id: str) -> None:
        """Register that a policy applies to a given AI system."""
        if self._redis is None:
            return
        try:
            await self._redis.sadd(_key_policy_index(ai_system_id), policy_id)
        except Exception as exc:
            logger.warning("redis_sadd_failed", error=str(exc))

    async def get_policy_ids_for_system(self, ai_system_id: str) -> set[str]:
        """Get all policy_ids that apply to an AI system."""
        if self._redis is None:
            return set()
        try:
            members = await self._redis.smembers(_key_policy_index(ai_system_id))
            return set(members)
        except Exception as exc:
            logger.warning("redis_smembers_failed", error=str(exc))
            return set()

    # ── Sliding-window rate limiter ───────────────────────────

    async def check_rate_limit(
        self,
        service: str,
        client_id: str,
        limit: int | None = None,
        window_seconds: int | None = None,
    ) -> tuple[bool, int]:
        """
        Enforce a sliding window rate limit using the Redis INCR / EXPIRE pattern.

        Returns (allowed: bool, current_count: int).
        Defaults to settings.RATE_LIMIT_REQUESTS / RATE_LIMIT_WINDOW_SECONDS.
        """
        limit = limit or self._settings.RATE_LIMIT_REQUESTS
        window_seconds = window_seconds or self._settings.RATE_LIMIT_WINDOW_SECONDS

        if self._redis is None:
            return True, 0  # fail open if Redis unavailable

        key = _key_ratelimit(service, client_id)
        try:
            pipe = self._redis.pipeline()
            pipe.incr(key)
            pipe.expire(key, window_seconds)
            results = await pipe.execute()
            count = int(results[0])
            return count <= limit, count
        except Exception as exc:
            logger.warning("redis_ratelimit_failed", error=str(exc))
            return True, 0  # fail open
