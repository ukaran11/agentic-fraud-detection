#!/usr/bin/env python
"""Seed ChromaDB with fraud pattern knowledge base."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def main():
    import os

    persist_dir = os.getenv("CHROMADB_PATH", "./chromadb_data")
    from knowledge_base.builder import build_knowledge_base

    logger.info("Building fraud pattern knowledge base at %s...", persist_dir)
    collection = build_knowledge_base(persist_directory=persist_dir)
    logger.info("Knowledge base ready. Collection count: %d", collection.count())


if __name__ == "__main__":
    main()
