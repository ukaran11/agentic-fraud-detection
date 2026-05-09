from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Optional

import chromadb
from chromadb.config import Settings as ChromaSettings
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

COLLECTION_NAME = "fraud_patterns"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
PATTERNS_FILE = Path(__file__).parent / "patterns" / "fraud_patterns.json"


def _get_client(persist_directory: Optional[str] = None) -> chromadb.ClientAPI:
    if persist_directory:
        return chromadb.PersistentClient(
            path=persist_directory,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
    return chromadb.EphemeralClient(
        settings=ChromaSettings(anonymized_telemetry=False)
    )


def build_knowledge_base(
    persist_directory: Optional[str] = None,
    patterns_file: Optional[Path] = None,
) -> chromadb.Collection:
    """
    Build ChromaDB collection from fraud_patterns.json.
    Returns the collection object.
    """
    patterns_path = patterns_file or PATTERNS_FILE
    with open(patterns_path, "r", encoding="utf-8") as f:
        patterns: list[dict] = json.load(f)

    logger.info("Loading embedding model %s...", EMBEDDING_MODEL)
    model = SentenceTransformer(EMBEDDING_MODEL)

    client = _get_client(persist_directory)

    # Delete existing collection if rebuilding
    try:
        client.delete_collection(COLLECTION_NAME)
        logger.info("Deleted existing collection '%s'.", COLLECTION_NAME)
    except Exception:
        pass

    collection = client.create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    documents: list[str] = []
    embeddings: list[list[float]] = []
    metadatas: list[dict] = []
    ids: list[str] = []

    for pattern in patterns:
        # Rich document text for embedding
        doc = (
            f"{pattern['pattern_name']}. {pattern['description']} "
            f"Risk indicators: {', '.join(pattern['risk_indicators'])}. "
            f"Severity: {pattern['severity']}. "
            f"Merchant categories: {', '.join(pattern['merchant_categories'])}. "
            f"Time patterns: {', '.join(pattern['time_patterns'])}."
        )
        documents.append(doc)
        ids.append(pattern["pattern_id"])
        metadatas.append(
            {
                "pattern_id": pattern["pattern_id"],
                "pattern_name": pattern["pattern_name"],
                "severity": pattern["severity"],
                "recommended_action": pattern["recommended_action"],
                "historical_cases": pattern["historical_cases"],
                "merchant_categories": json.dumps(pattern["merchant_categories"]),
                "risk_indicators": json.dumps(pattern["risk_indicators"]),
                "typical_amount_min": pattern["typical_amount_range"]["min"],
                "typical_amount_max": pattern["typical_amount_range"]["max"],
            }
        )

    logger.info("Embedding %d fraud patterns...", len(documents))
    embs = model.encode(documents, show_progress_bar=False).tolist()

    collection.add(
        documents=documents,
        embeddings=embs,
        metadatas=metadatas,
        ids=ids,
    )

    logger.info(
        "Knowledge base built: %d patterns in collection '%s'.",
        len(documents),
        COLLECTION_NAME,
    )
    return collection
