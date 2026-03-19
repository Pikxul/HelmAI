"""
Tests for Data Safety and Privacy — PII Redaction, Security Headers, Config Hardening.
"""

from __future__ import annotations

import pytest
from shared.utils.data_sanitizer import sanitize_pii, sanitize_dict
from shared.utils.crypto import compute_audit_checksum, verify_audit_chain


# ─── PII Sanitization Tests ───────────────────────────────────


@pytest.mark.security
class TestPIISanitization:
    """Verify PII patterns are properly detected and redacted."""

    def test_ssn_redaction(self):
        """SSN patterns must be scrubbed."""
        text = "Customer SSN is 123-45-6789 for account."
        result = sanitize_pii(text)
        assert "123-45-6789" not in result
        assert "[SSN REDACTED]" in result

    def test_credit_card_redaction(self):
        """Credit card numbers must be scrubbed."""
        text = "Card number: 4111-1111-1111-1111 on file."
        result = sanitize_pii(text)
        assert "4111-1111-1111-1111" not in result
        assert "[CC REDACTED]" in result

    def test_email_redaction(self):
        """Email addresses must be scrubbed."""
        text = "Contact user@example.com for details."
        result = sanitize_pii(text)
        assert "user@example.com" not in result
        assert "[EMAIL REDACTED]" in result

    def test_phone_redaction(self):
        """US phone numbers must be scrubbed."""
        text = "Call us at 555-123-4567 for help."
        result = sanitize_pii(text)
        assert "555-123-4567" not in result
        assert "[PHONE REDACTED]" in result

    def test_multiple_pii_types(self):
        """Multiple PII types in one string must all be scrubbed."""
        text = "SSN 111-22-3333, card 4111 1111 1111 1111, email foo@bar.com"
        result = sanitize_pii(text)
        assert "111-22-3333" not in result
        assert "4111 1111 1111 1111" not in result
        assert "foo@bar.com" not in result

    def test_clean_text_unchanged(self):
        """Text without PII should pass through unchanged."""
        text = "Hello, how can I help you today?"
        assert sanitize_pii(text) == text

    def test_dict_sanitization(self):
        """Nested dicts should have string values scrubbed."""
        data = {
            "user": "admin",
            "message": "SSN is 999-88-7777",
            "nested": {"email": "secret@corp.com"},
        }
        result = sanitize_dict(data)
        assert "999-88-7777" not in result["message"]
        assert "secret@corp.com" not in result["nested"]["email"]
        assert result["user"] == "admin"


# ─── Audit Chain Integrity Tests ──────────────────────────────


@pytest.mark.security
class TestAuditChainIntegrity:
    """Verify hash-chained audit log tamper detection."""

    def test_valid_chain(self):
        """A properly chained audit log should verify cleanly."""
        entries = []
        prev = ""
        for i in range(5):
            data = {"action": f"action_{i}", "user": "admin"}
            checksum = compute_audit_checksum(data, prev)
            entries.append({**data, "checksum": checksum})
            prev = checksum

        is_valid, broken_idx = verify_audit_chain(entries)
        assert is_valid is True
        assert broken_idx is None

    def test_tampered_chain(self):
        """A tampered entry must be detected."""
        entries = []
        prev = ""
        for i in range(5):
            data = {"action": f"action_{i}", "user": "admin"}
            checksum = compute_audit_checksum(data, prev)
            entries.append({**data, "checksum": checksum})
            prev = checksum

        # Tamper with entry 2
        entries[2]["action"] = "TAMPERED"

        is_valid, broken_idx = verify_audit_chain(entries)
        assert is_valid is False
        assert broken_idx == 2


# ─── Security Config Tests ────────────────────────────────────


@pytest.mark.security
class TestSecurityConfig:
    """Verify security config hardening."""

    def test_settings_have_data_safety_fields(self):
        """Config must include data safety settings."""
        from shared.config import get_settings
        settings = get_settings()
        assert hasattr(settings, "PII_REDACTION_ENABLED")
        assert hasattr(settings, "DATA_RETENTION_DAYS")
        assert hasattr(settings, "MIN_JWT_KEY_LENGTH")

    def test_pii_redaction_enabled_by_default(self):
        """PII redaction should be on by default."""
        from shared.config import get_settings
        settings = get_settings()
        assert settings.PII_REDACTION_ENABLED is True


# ─── Security Headers Tests ──────────────────────────────────


@pytest.mark.security
class TestSecurityHeaders:
    """Verify security headers are present in responses."""

    def test_gateway_security_headers(self, gateway_client):
        """Gateway responses should include security headers."""
        response = gateway_client.get("/health")
        assert response.status_code == 200
        # Check critical security headers
        assert response.headers.get("X-Content-Type-Options") == "nosniff"
        assert response.headers.get("X-Frame-Options") == "DENY"
        assert "Content-Security-Policy" in response.headers

    def test_auth_endpoint_no_cache(self, gateway_client):
        """Auth endpoints should have no-cache headers."""
        payload = {"email": "admin@helmai.io", "password": "admin123456"}
        response = gateway_client.post("/auth/login", json=payload)
        assert response.headers.get("Cache-Control") == "no-store, no-cache, must-revalidate, private"
