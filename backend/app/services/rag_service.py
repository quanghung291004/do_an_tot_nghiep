from __future__ import annotations

import os
from threading import Lock
from typing import Any

from qdrant_client import QdrantClient

from app.db.sqlite_manager import SQLiteManager
from app.generation.generator import RAGGenerator
from app.generation.pipeline import RAGPipeline
from app.retrieval.embeddings import EmbeddingService


class RAGService:
    def __init__(self) -> None:
        self._pipeline: RAGPipeline | None = None
        self._lock = Lock()
        self.client = QdrantClient(
            host=os.getenv("QDRANT_HOST", "localhost"),
            port=int(os.getenv("QDRANT_PORT", "6333")),
            api_key=os.getenv("QDRANT_API_KEY") or None,
        )
        self.db = SQLiteManager()

    def pipeline(self) -> RAGPipeline:
        if self._pipeline is None:
            with self._lock:
                if self._pipeline is None:
                    self._pipeline = RAGPipeline(
                        client=self.client,
                        db=self.db,
                        embedder=EmbeddingService(),
                        generator=RAGGenerator(),
                    )
        return self._pipeline

    def ask(self, query: str, domain: str) -> dict[str, Any]:
        return self.pipeline().run(
            query,
            domain,
            {
                "sparse": True,
                "hierarchical": True,
                "rerank": True,
                "final_top_k": 5,
                "dense_top_candidates": 20,
            },
        )

    def invalidate_bm25(self, domain: str | None = None) -> None:
        if self._pipeline is not None:
            self._pipeline.invalidate_bm25(domain)

    def close(self) -> None:
        self.client.close()
