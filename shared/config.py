"""Environment configuration management for HelmAI services."""

from __future__ import annotations

from enum import Enum
from functools import lru_cache
import warnings

from pydantic_settings import BaseSettings


class Environment(str, Enum):
    """Deployment environment."""

    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


class Settings(BaseSettings):
    """Application-wide settings loaded from environment variables."""

    # ─── Application ───────────────────────────────────────────
    APP_NAME: str = "helmai"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: Environment = Environment.DEVELOPMENT
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    # ─── Auth ──────────────────────────────────────────────────
    JWT_SECRET_KEY: str = "helmai-dev-secret-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_MINUTES: int = 10080  # 7 days

    # ─── Service URLs ──────────────────────────────────────────
    GATEWAY_URL: str = "http://localhost:8000"
    AI_REGISTRY_URL: str = "http://localhost:8001"
    POLICY_SERVICE_URL: str = "http://localhost:8002"
    ENFORCEMENT_ENGINE_URL: str = "http://localhost:8003"
    RISK_ENGINE_URL: str = "http://localhost:8004"
    INCIDENT_SERVICE_URL: str = "http://localhost:8005"
    ALERT_ORCHESTRATION_URL: str = "http://localhost:8006"

    # ─── Redis ─────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_POLICY_CACHE_TTL: int = 300  # 5 minutes
    REDIS_RISK_CACHE_TTL: int = 60  # 1 minute

    # ─── GCP ───────────────────────────────────────────────────
    GCP_PROJECT_ID: str = "helmai-dev"
    FIRESTORE_DATABASE: str = "(default)"
    BIGQUERY_DATASET: str = "helmai_audit"
    PUBSUB_ENFORCEMENT_TOPIC: str = "enforcement-verdicts"
    PUBSUB_INCIDENT_TOPIC: str = "incidents"
    PUBSUB_RISK_TOPIC: str = "risk-events"
    VERTEX_AI_LOCATION: str = "us-central1"
    VERTEX_AI_MODEL: str = "gemini-1.5-pro"

    # ─── Rate Limiting ─────────────────────────────────────────
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    # ─── SLO Targets (for monitoring) ──────────────────────────
    SLO_ENFORCEMENT_DETERMINISTIC_P95_MS: int = 250
    SLO_ENFORCEMENT_CONTEXTUAL_P95_MS: int = 900
    SLO_POLICY_PROPAGATION_SECONDS: int = 5

    # ─── Data Safety & Privacy ─────────────────────────────────
    PII_REDACTION_ENABLED: bool = True
    DATA_RETENTION_DAYS: int = 90
    MIN_JWT_KEY_LENGTH: int = 32

    model_config = {"env_prefix": "HELMAI_", "env_file": ".env", "case_sensitive": True}

    def validate_secrets(self) -> None:
        """Warn if security settings are insecure for non-development environments."""
        if self.ENVIRONMENT != Environment.DEVELOPMENT:
            if "dev-secret" in self.JWT_SECRET_KEY or "change" in self.JWT_SECRET_KEY.lower():
                warnings.warn(
                    "JWT_SECRET_KEY contains a default/insecure value. "
                    "Set a strong random secret for production.",
                    stacklevel=2,
                )
            if len(self.JWT_SECRET_KEY) < self.MIN_JWT_KEY_LENGTH:
                warnings.warn(
                    f"JWT_SECRET_KEY is too short ({len(self.JWT_SECRET_KEY)} chars). "
                    f"Minimum {self.MIN_JWT_KEY_LENGTH} characters recommended.",
                    stacklevel=2,
                )


@lru_cache
def get_settings() -> Settings:
    """Singleton settings instance — validates security configuration on first load."""
    settings = Settings()
    settings.validate_secrets()
    return settings
