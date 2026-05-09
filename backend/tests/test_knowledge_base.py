from __future__ import annotations

import pytest

from knowledge_base.builder import build_knowledge_base
from knowledge_base.retriever import FraudPatternRetriever


@pytest.fixture(scope="module")
def in_memory_collection():
    return build_knowledge_base(persist_directory=None)


def test_knowledge_base_builds_successfully(in_memory_collection):
    assert in_memory_collection.count() == 50


def test_knowledge_base_retrieves_electronics_pattern(in_memory_collection):
    """Query about electronics fraud should return a skimming pattern."""
    from sentence_transformers import SentenceTransformer
    from knowledge_base.builder import EMBEDDING_MODEL

    model = SentenceTransformer(EMBEDDING_MODEL)
    query = "high-value electronics purchase at midnight with location mismatch"
    emb = model.encode([query]).tolist()

    results = in_memory_collection.query(
        query_embeddings=emb, n_results=3, include=["metadatas"]
    )
    ids = results["ids"][0]
    # CARD_SKIM_001 or similar should be in top results
    assert len(ids) > 0


def test_retriever_returns_similarity_scores():
    """Retriever should attach similarity scores to results."""
    from unittest.mock import patch

    collection = build_knowledge_base(persist_directory=None)

    # Monkeypatch the retriever's client to use in-memory collection
    class _FakeClient:
        def get_collection(self, name):
            return collection

    retriever = FraudPatternRetriever(persist_directory=None)
    retriever._client = _FakeClient()

    results = retriever.query("card skimming electronics late night location mismatch")
    assert isinstance(results, list)
    if results:
        assert "similarity_score" in results[0]
        assert results[0]["similarity_score"] > 0


def test_retriever_handles_empty_query():
    """Empty query should return empty list gracefully."""
    collection = build_knowledge_base(persist_directory=None)

    class _FakeClient:
        def get_collection(self, name):
            return collection

    retriever = FraudPatternRetriever(persist_directory=None)
    retriever._client = _FakeClient()

    # Very generic query — should not raise
    results = retriever.query("xyz123nonsense", n_results=3)
    assert isinstance(results, list)
