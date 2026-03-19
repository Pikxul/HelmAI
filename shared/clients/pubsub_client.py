"""
Google Cloud Pub/Sub publisher client for HelmAI event streaming.

Topics (configured in settings):
    enforcement-verdicts    → published after every enforcement verdict
    incidents               → published when a new incident is created
    alerts                  → published when alert-orchestration triggers an alert

Idempotency:
    Every published message includes an `event_id` (UUID) and `published_at` timestamp.
    Subscribers MUST deduplicate on `event_id` to handle at-least-once delivery.
    The `event_id` is also returned to the caller for correlation / tracing.

Graceful degradation:
    If Pub/Sub is unavailable (no credentials, network error), publish() logs a warning
    and returns None rather than raising. Services continue normally.
    All publishes from the enforcement hot-path are fire-and-forget (asyncio.create_task).
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from shared.config import Settings, get_settings
from shared.utils.logger import get_logger

logger = get_logger("pubsub_client")


class PubSubClient:
    """
    Async Pub/Sub publisher with idempotency envelope and graceful degradation.

    Usage:
        client = PubSubClient()
        client.initialise()
        event_id = await client.publish(settings.PUBSUB_INCIDENT_TOPIC, payload_dict)
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._publisher: Any = None   # google.cloud.pubsub_v1.PublisherClient
        self._enabled = False

    def initialise(self) -> None:
        """Connect to Pub/Sub. Gracefully disables on failure."""
        try:
            from google.cloud import pubsub_v1  # type: ignore[import]
            self._publisher = pubsub_v1.PublisherClient()
            self._enabled = True
            logger.info("pubsub_connected", project=self._settings.GCP_PROJECT_ID)
        except Exception as exc:
            logger.warning(
                "pubsub_connect_failed",
                error=str(exc),
                note="event streaming disabled",
            )
            self._enabled = False

    async def publish(
        self,
        topic_id: str,
        payload: dict,
        *,
        event_id: str | None = None,
    ) -> str | None:
        """
        Publish a message to a Pub/Sub topic with idempotency envelope.

        The message is automatically wrapped with:
            event_id:       unique UUID (idempotency key for subscribers)
            published_at:   ISO-8601 UTC timestamp
            topic:          topic_id for routing context

        Args:
            topic_id: Short topic name (e.g. "incidents") — not the full path.
            payload: Dict payload to serialise as JSON.
            event_id: Optional caller-supplied event_id (use for retransmission).

        Returns:
            event_id on success, None on failure.
        """
        if not self._enabled or self._publisher is None:
            return None

        eid = event_id or str(uuid4())
        envelope = {
            "event_id": eid,
            "published_at": datetime.now(timezone.utc).isoformat(),
            "topic": topic_id,
            "payload": payload,
        }

        topic_path = self._publisher.topic_path(
            self._settings.GCP_PROJECT_ID, topic_id
        )
        data = json.dumps(envelope, default=str).encode("utf-8")

        loop = asyncio.get_event_loop()
        try:
            await loop.run_in_executor(
                None, lambda: self._publisher.publish(topic_path, data).result()
            )
            logger.info("pubsub_published", topic=topic_id, event_id=eid)
            return eid
        except Exception as exc:
            logger.warning("pubsub_publish_failed", topic=topic_id, error=str(exc))
            return None

    async def publish_enforcement_verdict(self, verdict_dict: dict) -> str | None:
        """Convenience wrapper for enforcement verdict events."""
        return await self.publish(
            self._settings.PUBSUB_ENFORCEMENT_TOPIC,
            verdict_dict,
        )

    async def publish_incident(self, incident_dict: dict) -> str | None:
        """Convenience wrapper for incident creation events."""
        return await self.publish(
            self._settings.PUBSUB_INCIDENT_TOPIC,
            incident_dict,
        )

    async def publish_alert(self, alert_dict: dict) -> str | None:
        """Convenience wrapper for alert trigger events."""
        return await self.publish(
            self._settings.PUBSUB_RISK_TOPIC,
            alert_dict,
        )


# ─── Module-level singleton ───────────────────────────────────

_instance: PubSubClient | None = None


def get_pubsub_client(settings: Settings | None = None) -> PubSubClient:
    """Return the singleton PubSubClient, connecting on first call."""
    global _instance
    if _instance is None:
        _instance = PubSubClient(settings=settings or get_settings())
        _instance.initialise()
    return _instance
