"""
Firestore persistence client for HelmAI.

Mode switching:
  - If GCP_ENABLED=true (or ENVIRONMENT != development AND GCP_PROJECT_ID is real):
      Uses google-cloud-firestore for durable storage.
  - Otherwise:
      Falls back to an in-memory dict store so services work without GCP credentials.

The mode is determined ONCE at startup via get_firestore_client() factory.
Services MUST import and await get_firestore_client() rather than constructing
FirestoreClient directly — this ensures the correct backend is chosen.

Collections:
    policies          → Policy documents
    ai_systems        → AI system registry
    incidents         → Incident records
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from shared.config import Environment, Settings, get_settings
from shared.utils.logger import get_logger

logger = get_logger("firestore_client")


# ─── Backend protocol ────────────────────────────────────────


class FirestoreClient:
    """
    Async Firestore wrapper with explicit GCP / in-memory mode switching.

    Constructor is not called directly — use module-level `get_firestore_client()`.
    """

    def __init__(self, *, gcp_enabled: bool, settings: Settings) -> None:
        self._gcp_enabled = gcp_enabled
        self._settings = settings
        self._db: Any = None          # google.cloud.firestore.AsyncClient
        self._memory: dict[str, dict[str, dict]] = {}  # collection → {doc_id → data}

    async def initialise(self) -> None:
        """Connect to Firestore (no-op for in-memory mode)."""
        if not self._gcp_enabled:
            logger.info("firestore_mode", backend="in_memory")
            return
        try:
            from google.cloud import firestore  # type: ignore[import]
            self._db = firestore.AsyncClient(
                project=self._settings.GCP_PROJECT_ID,
                database=self._settings.FIRESTORE_DATABASE,
            )
            logger.info("firestore_mode", backend="gcp", project=self._settings.GCP_PROJECT_ID)
        except Exception as exc:
            logger.warning(
                "firestore_gcp_connect_failed",
                error=str(exc),
                fallback="in_memory",
            )
            self._gcp_enabled = False  # graceful fallback

    # ── CRUD ──────────────────────────────────────────────────

    async def get(self, collection: str, doc_id: str) -> dict | None:
        """Retrieve a document by ID.  Returns None if not found."""
        if self._gcp_enabled and self._db is not None:
            doc = await self._db.collection(collection).document(doc_id).get()
            return doc.to_dict() if doc.exists else None
        return self._memory.get(collection, {}).get(doc_id)

    async def set(self, collection: str, doc_id: str, data: dict) -> None:
        """Create or overwrite a document. Adds 'updated_at' timestamp automatically."""
        data = {**data, "updated_at": datetime.now(timezone.utc).isoformat()}
        if self._gcp_enabled and self._db is not None:
            await self._db.collection(collection).document(doc_id).set(data)
            return
        self._memory.setdefault(collection, {})[doc_id] = data

    async def update(self, collection: str, doc_id: str, fields: dict) -> bool:
        """Partial update of an existing document. Returns False if not found."""
        if self._gcp_enabled and self._db is not None:
            ref = self._db.collection(collection).document(doc_id)
            await ref.update({**fields, "updated_at": datetime.now(timezone.utc).isoformat()})
            return True
        coll = self._memory.get(collection, {})
        if doc_id not in coll:
            return False
        coll[doc_id].update(fields)
        coll[doc_id]["updated_at"] = datetime.now(timezone.utc).isoformat()
        return True

    async def delete(self, collection: str, doc_id: str) -> bool:
        """Delete a document. Returns False if not found."""
        if self._gcp_enabled and self._db is not None:
            await self._db.collection(collection).document(doc_id).delete()
            return True
        coll = self._memory.get(collection, {})
        if doc_id not in coll:
            return False
        del coll[doc_id]
        return True

    async def list(
        self,
        collection: str,
        filters: dict[str, Any] | None = None,
        order_by: str | None = None,
        limit: int = 100,
    ) -> list[dict]:
        """
        List documents in a collection with optional equality filters.

        Args:
            collection: Firestore collection name.
            filters: {field: value} equality filters.
            order_by: Field name to order by (ascending).
            limit: Maximum documents to return.
        """
        filters = filters or {}
        if self._gcp_enabled and self._db is not None:
            query = self._db.collection(collection)
            for field_name, value in filters.items():
                query = query.where(field_name, "==", value)
            if order_by:
                query = query.order_by(order_by)
            query = query.limit(limit)
            docs = await query.get()
            return [d.to_dict() for d in docs if d.exists]

        # In-memory path
        items = list(self._memory.get(collection, {}).values())
        for field_name, value in filters.items():
            items = [d for d in items if d.get(field_name) == value]
        if order_by:
            items = sorted(items, key=lambda d: d.get(order_by, ""))
        return items[:limit]


# ─── Module-level singleton factory ──────────────────────────

_instance: FirestoreClient | None = None


def _is_gcp_enabled(settings: Settings) -> bool:
    """
    Determine whether real Firestore should be used.

    Rules (in order):
    1. Env var HELMAI_GCP_ENABLED=false → always in-memory.
    2. Env var HELMAI_GCP_ENABLED=true  → always GCP.
    3. Development environment          → in-memory (safe default).
    4. Staging / Production             → GCP.
    """
    explicit = os.getenv("HELMAI_GCP_ENABLED", "").lower()
    if explicit == "false":
        return False
    if explicit == "true":
        return True
    return settings.ENVIRONMENT != Environment.DEVELOPMENT


async def get_firestore_client(settings: Settings | None = None) -> FirestoreClient:
    """Return the singleton FirestoreClient, initialising it on first call."""
    global _instance
    if _instance is None:
        s = settings or get_settings()
        _instance = FirestoreClient(gcp_enabled=_is_gcp_enabled(s), settings=s)
        await _instance.initialise()
    return _instance


def reset_firestore_client() -> None:
    """Reset singleton — used in tests to force re-initialisation."""
    global _instance
    _instance = None
