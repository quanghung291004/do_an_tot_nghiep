"""Reusable retrieval-to-generation pipelines for VH-RAG ablation runs."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from qdrant_client import QdrantClient

from app.db.sqlite_manager import SQLiteManager
from app.retrieval.embeddings import EmbeddingService
from app.retrieval.hybrid import HybridRetriever
from app.retrieval.reranker import RerankerService
from app.retrieval.sparse import BM25Index

from .generator import RAGGenerator, REFUSAL_ANSWER

PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = PROJECT_ROOT / "backend"


class RAGPipeline:
    """Run flat, hybrid or VH-RAG retrieval with one shared generation contract."""

    def __init__(
        self,
        *,
        client: QdrantClient,
        db: SQLiteManager,
        embedder: EmbeddingService,
        generator: RAGGenerator | None = None,
    ) -> None:
        self.client = client
        self.db = db
        self.embedder = embedder
        self.generator = generator
        self._bm25: dict[str, BM25Index] = {}
        self._reranker_service: RerankerService | None = None
        self._nodes: dict[str, list[dict[str, Any]]] = {}

    def _collection(self, domain: str, hierarchical: bool) -> str:
        key = "COLLECTION_LAW" if domain == "phap_luat" else "COLLECTION_EDU"
        base = os.getenv(key, f"kb_{domain}")
        return f"{base}_hierarchical" if hierarchical else base

    def invalidate_bm25(self, domain: str | None = None) -> None:
        if domain is None:
            self._bm25.clear()
        else:
            self._bm25.pop(domain, None)

    def _bm25_index(self, domain: str) -> BM25Index:
        if domain not in self._bm25:
            path = BACKEND_ROOT / "data" / "bm25_indices" / f"{domain}.pkl"
            self._bm25[domain] = BM25Index.load(path)
        return self._bm25[domain]

    def _reranker(self) -> RerankerService:
        if self._reranker_service is None:
            self._reranker_service = RerankerService(
                os.getenv("RERANKER_MODEL", "BAAI/bge-reranker-large")
            )
        return self._reranker_service

    def _dense(self, query: str, domain: str, limit: int) -> list[dict[str, Any]]:
        points = self.client.search(
            collection_name=self._collection(domain, hierarchical=False),
            query_vector=self.embedder.embed_query(query),
            limit=limit,
            with_payload=True,
        )
        return [
            {
                **dict(point.payload or {}),
                "dense_rank": rank,
                "dense_score": float(point.score),
                "rrf_score": float(point.score),
            }
            for rank, point in enumerate(points, start=1)
        ]

    def _hybrid_candidates(
        self, query: str, domain: str, top_k: int
    ) -> list[dict[str, Any]]:
        retriever = HybridRetriever(
            client=self.client,
            embedder=self.embedder,
            bm25_index=self._bm25_index(domain),
            collection_name=self._collection(domain, hierarchical=True),
        )
        return retriever.retrieve(query, top_k=top_k, top_candidates=top_k)

    def retrieve(
        self,
        query: str,
        domain: str,
        *,
        sparse: bool,
        hierarchical: bool,
        rerank: bool,
        final_top_k: int = 5,
        top_candidates: int = 20,
    ) -> list[dict[str, Any]]:
        if sparse and not hierarchical:
            raise ValueError("BM25 hybrid configuration requires hierarchical chunks")
        if sparse:
            candidates = self._hybrid_candidates(
                query, domain, top_candidates if rerank else final_top_k
            )
            if rerank:
                return self._reranker().rerank(query, candidates, top_k=final_top_k)
            return candidates
        return self._dense(query, domain, final_top_k)

    def _document_nodes(self, document_id: str) -> list[dict[str, Any]]:
        if document_id not in self._nodes:
            self._nodes[document_id] = self.db.get_nodes_by_document(document_id)
        return self._nodes[document_id]

    def _resolve_flat_node_ids(self, item: dict[str, Any]) -> list[str]:
        document_id = str(item.get("document_id", ""))
        direct: list[str] = []
        for number in re.findall(
            r"Điều\s+(\d+)", str(item.get("text", "")), re.IGNORECASE
        ):
            node_id = f"{document_id}:dieu_{number}"
            if self.db.get_node_by_id(node_id):
                direct.append(node_id)
        if direct:
            return list(dict.fromkeys(direct))

        page_number = int(item.get("page_number") or 0)
        candidates = self._document_nodes(document_id)
        overlapping = [
            node
            for node in candidates
            if int(node["page_start"]) <= page_number <= int(node["page_end"])
        ]
        if overlapping:
            best = max(
                overlapping,
                key=lambda node: len(
                    set(str(item.get("text", "")).lower().split())
                    & set(str(node["full_text"]).lower().split())
                ),
            )
            return [str(best["node_id"])]
        return []

    def materialize_contexts(
        self, retrieved: list[dict[str, Any]], *, hierarchical: bool
    ) -> tuple[list[dict[str, Any]], list[str]]:
        contexts: list[dict[str, Any]] = []
        node_ids: list[str] = []
        for item in retrieved:
            if hierarchical:
                candidate_ids = (
                    [str(item["parent_id"])] if item.get("parent_id") else []
                )
            else:
                candidate_ids = self._resolve_flat_node_ids(item)
            for node_id in candidate_ids:
                if node_id in node_ids:
                    continue
                node = self.db.get_node_by_id(node_id)
                if not node:
                    continue
                document = self.db.get_document_by_id(str(node["document_id"])) or {}
                node_ids.append(node_id)
                contexts.append(
                    {
                        **item,
                        **node,
                        "node_id": node_id,
                        "parent_id": node_id,
                        "document_id": node["document_id"],
                        "filename": document.get("filename", item.get("filename")),
                        "domain": document.get("domain", item.get("domain")),
                    }
                )
            if not candidate_ids:
                contexts.append(dict(item))
        return contexts, node_ids

    def run(
        self,
        query: str,
        domain: str,
        configuration: dict[str, Any],
    ) -> dict[str, Any]:
        sparse = bool(configuration.get("sparse"))
        hierarchical = bool(configuration.get("hierarchical"))
        rerank = bool(configuration.get("rerank"))
        final_top_k = int(configuration.get("final_top_k", 5))
        candidate_k = int(configuration.get("dense_top_candidates", 20))
        retrieved = self.retrieve(
            query,
            domain,
            sparse=sparse,
            hierarchical=hierarchical,
            rerank=rerank,
            final_top_k=final_top_k,
            top_candidates=candidate_k,
        )
        contexts, node_ids = self.materialize_contexts(
            retrieved, hierarchical=hierarchical
        )
        refusal_threshold = float(os.getenv("RERANK_REFUSAL_THRESHOLD", "0.505"))
        low_rerank_confidence = not retrieved or (
            float(retrieved[0].get("rerank_score", 0.0)) < refusal_threshold
        )
        if rerank and low_rerank_confidence:
            return {
                "answer": REFUSAL_ANSWER,
                "citations": [],
                "refused": True,
                "retrieved": retrieved,
                "retrieved_ids": node_ids,
                "retrieved_contexts": [
                    str(item.get("full_text") or item.get("text", ""))
                    for item in contexts
                ],
                "contexts": contexts,
            }
        generated = (
            self.generator.generate(query, contexts)
            if self.generator
            else {"answer": "", "citations": [], "refused": False}
        )
        return {
            **generated,
            "retrieved": retrieved,
            "retrieved_ids": node_ids,
            "retrieved_contexts": [
                str(item.get("full_text") or item.get("text", "")) for item in contexts
            ],
            "contexts": contexts,
        }
