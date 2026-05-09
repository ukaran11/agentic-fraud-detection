from __future__ import annotations

import json
import logging
from typing import Optional

import chromadb
from chromadb.config import Settings as ChromaSettings
from sentence_transformers import SentenceTransformer

from .builder import COLLECTION_NAME, EMBEDDING_MODEL, _get_client

logger = logging.getLogger(__name__)

_embedding_model: Optional[SentenceTransformer] = None


def _get_embedding_model() -> SentenceTransformer:
    global _embedding_model
    if _embedding_model is None:
        _embedding_model = SentenceTransformer(EMBEDDING_MODEL)
    return _embedding_model


class FraudPatternRetriever:
    """Query ChromaDB for fraud patterns matching a transaction."""

    def __init__(self, persist_directory: Optional[str] = None):
        self._client = _get_client(persist_directory)
        self._collection: Optional[chromadb.Collection] = None

    def _get_collection(self) -> chromadb.Collection:
        if self._collection is None:
            self._collection = self._client.get_collection(COLLECTION_NAME)
        return self._collection

    def query(
        self,
        transaction_description: str,
        n_results: int = 3,
    ) -> list[dict]:
        """
        Query the fraud pattern KB with a natural-language transaction description.
        Returns list of matched patterns with similarity scores.
        """
        model = _get_embedding_model()
        query_embedding = model.encode([transaction_description]).tolist()

        collection = self._get_collection()
        results = collection.query(
            query_embeddings=query_embedding,
            n_results=min(n_results, collection.count()),
            include=["documents", "metadatas", "distances"],
        )

        matched: list[dict] = []
        if not results["ids"] or not results["ids"][0]:
            return matched

        for idx in range(len(results["ids"][0])):
            distance = results["distances"][0][idx]
            similarity = 1.0 - distance  # cosine distance → similarity
            meta = results["metadatas"][0][idx]
            matched.append(
                {
                    "pattern_id": meta["pattern_id"],
                    "pattern_name": meta["pattern_name"],
                    "severity": meta["severity"],
                    "recommended_action": meta["recommended_action"],
                    "historical_cases": meta["historical_cases"],
                    "similarity_score": round(similarity, 4),
                    "risk_indicators": json.loads(meta.get("risk_indicators", "[]")),
                    "description": results["documents"][0][idx],
                }
            )

        return matched
