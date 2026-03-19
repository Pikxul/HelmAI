"""
Mock utilities for HelmAI service testing.
Mocks Google Cloud services (Firestore, BigQuery, Pub/Sub, Vertex AI) and Redis.
"""

from __future__ import annotations

from unittest.mock import MagicMock


def mock_redis() -> MagicMock:
    """Mock Redis client."""
    mock = MagicMock()
    mock.get.return_value = None
    mock.set.return_value = True
    return mock


def mock_firestore() -> MagicMock:
    """Mock Firestore client."""
    mock = MagicMock()
    # Mock collection -> document -> get
    doc_mock = MagicMock()
    doc_mock.exists = False
    doc_mock.to_dict.return_value = {}
    
    mock.collection.return_value.document.return_value.get.return_value = doc_mock
    return mock


def mock_pubsub() -> MagicMock:
    """Mock Pub/Sub publisher client."""
    mock = MagicMock()
    mock.publish.return_value = MagicMock()
    return mock


def mock_vertex_ai() -> MagicMock:
    """Mock Vertex AI GenerativeModel."""
    model_mock = MagicMock()
    response_mock = MagicMock()
    response_mock.text = "Mock LLM response for policy evaluation."
    model_mock.generate_content.return_value = response_mock
    return model_mock


class MockAuditChain:
    """Mock utility for testing hash chaining without complex setup."""
    def __init__(self):
        self.chain = []
        self.last_hash = ""

    def add(self, data: str) -> str:
        import hashlib
        h = hashlib.sha256((data + self.last_hash).encode()).hexdigest()
        self.chain.append(h)
        self.last_hash = h
        return h
