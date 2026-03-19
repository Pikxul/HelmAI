"""Cryptographic utilities — hashing, HMAC, audit chain integrity."""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from typing import Any


def sha256_hash(data: str) -> str:
    """Compute SHA-256 hash of a string."""
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def compute_audit_checksum(entry_data: dict[str, Any], previous_checksum: str = "") -> str:
    """
    Compute checksum for an audit entry using hash chaining.

    checksum[n] = SHA-256(canonical_json(entry[n]) + checksum[n-1])

    This provides tamper detection across the audit chain.
    """
    canonical = json.dumps(entry_data, sort_keys=True, separators=(",", ":"))
    payload = canonical + previous_checksum
    return sha256_hash(payload)


def verify_audit_chain(entries: list[dict[str, Any]]) -> tuple[bool, int | None]:
    """
    Verify integrity of an audit chain.

    Returns (is_valid, first_broken_index).
    If valid, returns (True, None).
    """
    previous_checksum = ""
    for i, entry in enumerate(entries):
        stored_checksum = entry.get("checksum", "")
        entry_data = {k: v for k, v in entry.items() if k != "checksum"}
        expected = compute_audit_checksum(entry_data, previous_checksum)
        if expected != stored_checksum:
            return False, i
        previous_checksum = stored_checksum
    return True, None


def generate_hmac(key: str, message: str) -> str:
    """Generate HMAC-SHA256 signature."""
    return hmac.HMAC(key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_hmac(key: str, message: str, signature: str) -> bool:
    """Constant-time HMAC verification."""
    expected = generate_hmac(key, message)
    return hmac.compare_digest(expected, signature)


def generate_api_key() -> str:
    """Generate a secure random API key."""
    return f"hlm_{secrets.token_urlsafe(32)}"


def generate_request_id() -> str:
    """Generate a unique request ID."""
    return secrets.token_hex(16)
