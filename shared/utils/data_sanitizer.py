"""
PII Data Sanitizer — scrubs sensitive data from strings before logging or error output.

Patterns detected and redacted:
- Social Security Numbers (SSN)
- Credit Card Numbers
- Email Addresses
- Phone Numbers (US format)
- IP Addresses (optional)

Usage:
    from shared.utils.data_sanitizer import sanitize_pii, pii_scrub_processor

    # Direct sanitization
    clean = sanitize_pii("Contact SSN 123-45-6789")
    # -> "Contact SSN [SSN REDACTED]"

    # As structlog processor (added in logger.py)
    # Automatically scrubs all log output
"""

from __future__ import annotations

import re
from typing import Any

from shared.config import get_settings

# ─── PII Detection Patterns ───────────────────────────────────

_PII_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("CREDIT_CARD", re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b")),
    ("EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")),
    ("PHONE_US", re.compile(r"\b(?:\+1[-\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b")),
    ("IP_ADDRESS", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
]

_REDACTION_MAP: dict[str, str] = {
    "SSN": "[SSN REDACTED]",
    "CREDIT_CARD": "[CC REDACTED]",
    "EMAIL": "[EMAIL REDACTED]",
    "PHONE_US": "[PHONE REDACTED]",
    "IP_ADDRESS": "[IP REDACTED]",
}


def sanitize_pii(text: str, redact_ip: bool = False) -> str:
    """
    Scrub PII from a string, replacing matches with redaction tokens.

    Args:
        text: Input text to sanitize.
        redact_ip: Whether to also redact IP addresses (disabled by default
                   since IPs are often needed in logs for debugging).

    Returns:
        Sanitized text with PII replaced by redaction tokens.
    """
    for pii_type, pattern in _PII_PATTERNS:
        if pii_type == "IP_ADDRESS" and not redact_ip:
            continue
        text = pattern.sub(_REDACTION_MAP[pii_type], text)
    return text


def sanitize_dict(data: dict[str, Any], redact_ip: bool = False) -> dict[str, Any]:
    """Recursively sanitize all string values in a dictionary."""
    sanitized: dict[str, Any] = {}
    for key, value in data.items():
        if isinstance(value, str):
            sanitized[key] = sanitize_pii(value, redact_ip)
        elif isinstance(value, dict):
            sanitized[key] = sanitize_dict(value, redact_ip)
        elif isinstance(value, list):
            sanitized[key] = [
                sanitize_pii(v, redact_ip) if isinstance(v, str) else v for v in value
            ]
        else:
            sanitized[key] = value
    return sanitized


def pii_scrub_processor(
    logger: Any, method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """
    Structlog processor that scrubs PII from all log event values.

    Add to structlog processor chain to prevent PII leaking into log output.
    Only active when PII_REDACTION_ENABLED is True in settings.
    """
    try:
        settings = get_settings()
        if not getattr(settings, "PII_REDACTION_ENABLED", True):
            return event_dict
    except Exception:
        # If settings aren't available yet (early startup), scrub by default
        pass

    scrubbed: dict[str, Any] = {}
    for key, value in event_dict.items():
        if isinstance(value, str):
            scrubbed[key] = sanitize_pii(value)
        elif isinstance(value, dict):
            scrubbed[key] = sanitize_dict(value)
        else:
            scrubbed[key] = value
    return scrubbed
