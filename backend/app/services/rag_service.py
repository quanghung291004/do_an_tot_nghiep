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

    def ask(
        self, query: str, domain: str, *, user: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        active_docs = self.db.list_documents(domain=domain, include_deleted=False)
        active_doc_ids = {str(doc["id"]) for doc in active_docs}
        allowed_doc_ids = {
            str(doc["id"])
            for doc in active_docs
            if self.db.can_access_document(doc, user)
        }
        final_top_k = int(os.getenv("RAG_FINAL_TOP_K", "3"))
        top_candidates = int(os.getenv("RAG_TOP_CANDIDATES", "12"))
        return self.pipeline().run(
            query,
            domain,
            {
                "sparse": True,
                "hierarchical": True,
                "rerank": True,
                "final_top_k": final_top_k,
                "dense_top_candidates": top_candidates,
            },
            allowed_doc_ids=allowed_doc_ids,
            active_doc_ids=active_doc_ids,
        )

    def invalidate_bm25(self, domain: str | None = None) -> None:
        if self._pipeline is not None:
            self._pipeline.invalidate_bm25(domain)

    def close(self) -> None:
        self.client.close()
