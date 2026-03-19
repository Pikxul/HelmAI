"""
BigQuery audit trail client for HelmAI.

Table: {project}.helmai_audit.enforcement_verdicts

Schema (all required fields):
    verdict_id          STRING   NOT NULL
    request_id          STRING   NOT NULL
    ai_system_id        STRING   NOT NULL
    action              STRING   NOT NULL   (ALLOW|MODIFY|BLOCK|ESCALATE)
    violations          JSON     NOT NULL   (serialised list)
    evaluation_path     STRING   NOT NULL
    latency_ms          FLOAT    NOT NULL
    sha256_hash         STRING   NOT NULL   (current hash in audit chain)
    previous_hash       STRING   NOT NULL   (previous hash — "" for first entry)
    verdict_status      STRING   NOT NULL   (NORMAL|DEGRADED)
    timestamp           TIMESTAMP NOT NULL

Partitioning: DATE(timestamp) — controls query cost at scale.
Clustering: ai_system_id, action — optimises the most common filter patterns.

Graceful degradation: if BigQuery is unavailable (no credentials, network, etc.)
insert failures are logged as warnings but never surfaced to callers.
All inserts are fire-and-forget (asyncio.create_task) in the enforcement hot-path.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any

from shared.config import Settings, get_settings
from shared.utils.logger import get_logger

logger = get_logger("bigquery_client")

# BigQuery table reference
_DATASET = "helmai_audit"
_TABLE = "enforcement_verdicts"

# DDL for table creation (run once via infrastructure scripts / Terraform)
TABLE_SCHEMA_DDL = f"""
CREATE TABLE IF NOT EXISTS `{{project}}.{_DATASET}.{_TABLE}`
(
    verdict_id      STRING    NOT NULL,
    request_id      STRING    NOT NULL,
    ai_system_id    STRING    NOT NULL,
    action          STRING    NOT NULL,
    violations      STRING    NOT NULL,
    evaluation_path STRING    NOT NULL,
    latency_ms      FLOAT64   NOT NULL,
    sha256_hash     STRING    NOT NULL,
    previous_hash   STRING    NOT NULL,
    verdict_status  STRING    NOT NULL,
    timestamp       TIMESTAMP NOT NULL
)
PARTITION BY DATE(timestamp)
CLUSTER BY ai_system_id, action
OPTIONS (
    partition_expiration_days = 90,
    require_partition_filter  = FALSE
);
"""


class BigQueryAuditClient:
    """
    Streams enforcement verdicts to BigQuery for immutable audit logging.

    Usage (fire-and-forget from enforcement route):
        bq = BigQueryAuditClient()
        asyncio.create_task(bq.stream_enforcement_verdict(verdict, prev_hash))
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._client: Any = None   # google.cloud.bigquery.Client — lazy init
        self._enabled = False

    def initialise(self) -> None:
        """Try to connect to BigQuery. Gracefully disables on failure."""
        try:
            from google.cloud import bigquery  # type: ignore[import]
            self._client = bigquery.Client(project=self._settings.GCP_PROJECT_ID)
            self._enabled = True
            logger.info("bigquery_connected", project=self._settings.GCP_PROJECT_ID)
        except Exception as exc:
            logger.warning(
                "bigquery_connect_failed",
                error=str(exc),
                note="audit streaming disabled",
            )
            self._enabled = False

    async def stream_enforcement_verdict(
        self,
        verdict_dict: dict,
        previous_hash: str = "",
    ) -> None:
        """
        Stream a single enforcement verdict row to BigQuery.

        This is designed to be called via asyncio.create_task() so it does not
        block the enforcement response path.

        Args:
            verdict_dict: EnforcementVerdict serialised as dict (model_dump).
            previous_hash: SHA-256 hash of the previous audit entry — forms the chain.
        """
        if not self._enabled or self._client is None:
            return

        row = self._build_row(verdict_dict, previous_hash)
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, self._insert_row, row)

    def _build_row(self, verdict: dict, previous_hash: str) -> dict:
        """Build a flat BigQuery row from an EnforcementVerdict dict."""
        ts_raw = verdict.get("timestamp")
        if isinstance(ts_raw, str):
            ts = ts_raw
        elif isinstance(ts_raw, datetime):
            ts = ts_raw.isoformat()
        else:
            ts = datetime.now(timezone.utc).isoformat()

        violations_raw = verdict.get("violations", [])
        if not isinstance(violations_raw, str):
            violations_raw = json.dumps(violations_raw, default=str)

        return {
            "verdict_id": verdict.get("verdict_id", ""),
            "request_id": verdict.get("request_id", ""),
            "ai_system_id": verdict.get("ai_system_id", ""),
            "action": str(verdict.get("action", "")),
            "violations": violations_raw,
            "evaluation_path": str(verdict.get("evaluation_path", "")),
            "latency_ms": float(verdict.get("latency_ms", 0.0)),
            "sha256_hash": str(verdict.get("sha256_hash", "")),
            "previous_hash": previous_hash,
            "verdict_status": str(verdict.get("verdict_status", "NORMAL")),
            "timestamp": ts,
        }

    def _insert_row(self, row: dict) -> None:
        """Synchronous BigQuery streaming insert (runs in executor)."""
        try:
            table_ref = (
                f"{self._settings.GCP_PROJECT_ID}"
                f".{self._settings.BIGQUERY_DATASET}"
                f".{_TABLE}"
            )
            errors = self._client.insert_rows_json(table_ref, [row])
            if errors:
                logger.warning(
                    "bigquery_insert_errors",
                    verdict_id=row.get("verdict_id"),
                    errors=errors,
                )
            else:
                logger.info("bigquery_verdict_streamed", verdict_id=row.get("verdict_id"))
        except Exception as exc:
            logger.warning(
                "bigquery_insert_failed",
                verdict_id=row.get("verdict_id"),
                error=str(exc),
            )


# ─── Module-level singleton ───────────────────────────────────

_instance: BigQueryAuditClient | None = None


def get_bigquery_client(settings: Settings | None = None) -> BigQueryAuditClient:
    """Return the singleton BigQueryAuditClient, connecting on first call."""
    global _instance
    if _instance is None:
        _instance = BigQueryAuditClient(settings=settings or get_settings())
        _instance.initialise()
    return _instance
