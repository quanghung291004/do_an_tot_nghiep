"""Dense + Vietnamese BM25 retrieval with Reciprocal Rank Fusion."""

from __future__ import annotations

from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchAny

from .embeddings import EmbeddingService
from .sparse import BM25Index


class HybridRetriever:
    """Retrieve hierarchical child chunks and fuse dense/sparse ranks."""

    def __init__(
        self,
        client: QdrantClient,
        embedder: EmbeddingService,
        bm25_index: BM25Index,
        collection_name: str,
        rrf_k: int = 60,
    ) -> None:
        self.client = client
        self.embedder = embedder
        self.bm25_index = bm25_index
        self.collection_name = collection_name
        self.rrf_k = rrf_k

    def dense_search(
        self,
        query: str,
        top_k: int = 20,
        *,
        allowed_doc_ids: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        if allowed_doc_ids is not None and not allowed_doc_ids:
            return []
        vector = self.embedder.embed_query(query)
        query_filter = (
            Filter(
                must=[
                    FieldCondition(
                        key="document_id",
                        match=MatchAny(any=sorted(allowed_doc_ids)),
                    )
                ]
            )
            if allowed_doc_ids is not None
            else None
        )
        points = self.client.search(
            collection_name=self.collection_name,
            query_vector=vector,
            query_filter=query_filter,
            limit=top_k,
            with_payload=True,
        )
        results: list[dict[str, Any]] = []
        for rank, point in enumerate(points, start=1):
            payload = dict(point.payload or {})
            results.append(
                {
                    "chunk_id": payload.get("chunk_id", str(point.id)),
                    "parent_id": payload.get("parent_id"),
                    "document_id": payload.get("document_id"),
                    "domain": payload.get("domain"),
                    "text": payload.get("text", ""),
                    "page_number": payload.get("page_number"),
                    "dense_rank": rank,
                    "dense_score": float(point.score),
                }
            )
        return results

    def sparse_search(
        self,
        query: str,
        top_k: int = 20,
        *,
        allowed_doc_ids: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        return self.bm25_index.search(
            query, top_k=top_k, allowed_doc_ids=allowed_doc_ids
        )

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        top_candidates: int = 20,
        *,
        allowed_doc_ids: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        dense_results = self.dense_search(
            query, top_candidates, allowed_doc_ids=allowed_doc_ids
        )
        sparse_results = self.sparse_search(
            query, top_candidates, allowed_doc_ids=allowed_doc_ids
        )
        by_chunk: dict[str, dict[str, Any]] = {}

        for result in dense_results:
            chunk_id = str(result["chunk_id"])
            by_chunk.setdefault(chunk_id, {}).update(result)
        for result in sparse_results:
            chunk_id = str(result["chunk_id"])
            by_chunk.setdefault(chunk_id, {}).update(result)

        for result in by_chunk.values():
            dense_rank = result.get("dense_rank")
            sparse_rank = result.get("sparse_rank")
            result["rrf_score"] = (1 / (self.rrf_k + dense_rank) if dense_rank else 0) + (
                1 / (self.rrf_k + sparse_rank) if sparse_rank else 0
            )
            result.setdefault("dense_score", 0.0)
            result.setdefault("sparse_score", 0.0)
            result.setdefault("dense_rank", None)
            result.setdefault("sparse_rank", None)

        return sorted(by_chunk.values(), key=lambda item: item["rrf_score"], reverse=True)[:top_k]
