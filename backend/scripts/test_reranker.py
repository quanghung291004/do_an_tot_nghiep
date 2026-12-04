"""Evaluate two-stage Hybrid Retrieval -> Cross-Encoder Re-ranking."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from qdrant_client import QdrantClient

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_ROOT))
load_dotenv(BACKEND_ROOT / ".env")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from app.db.sqlite_manager import SQLiteManager  # noqa: E402
from app.retrieval.embeddings import EmbeddingService  # noqa: E402
from app.retrieval.hybrid import HybridRetriever  # noqa: E402
from app.retrieval.reranker import RerankerService  # noqa: E402
from app.retrieval.sparse import BM25Index  # noqa: E402

SAMPLE_QUERIES = {
    "phap_luat": "Thời giờ làm việc của người làm công việc đặc biệt nặng nhọc, độc hại được quy định thế nào?",
    "giao_duc": "Điều kiện để sinh viên được công nhận tốt nghiệp và cấp bằng là gì?",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Test two-stage VH-RAG retrieval")
    parser.add_argument("--domain", choices=("phap_luat", "giao_duc"), default="phap_luat")
    parser.add_argument("--query")
    parser.add_argument("--candidates", type=int, default=10)
    parser.add_argument("--top-k", type=int, default=3)
    return parser.parse_args()


def print_stage_one(candidates: list[dict[str, object]]) -> None:
    print("\n=== GIAI ĐOẠN 1: TOP 10 HYBRID RRF CANDIDATES ===")
    print("rank | rrf_score | page | chunk_id | text")
    print("-" * 120)
    for rank, item in enumerate(candidates, start=1):
        text = str(item.get("text", "")).replace("\n", " ")[:100]
        print(
            f"{rank:>4} | {float(item.get('rrf_score', 0.0)):.6f} | "
            f"{item.get('page_number')} | {item.get('chunk_id')} | {text}"
        )


def print_stage_two(results: list[dict[str, object]]) -> None:
    print("\n=== GIAI ĐOẠN 2: TOP 3 CROSS-ENCODER RE-RANKED ===")
    print("rerank_rank | rerank_score | initial_rank -> rerank_rank | page | chunk_id | text")
    print("-" * 130)
    for item in results:
        text = str(item.get("text", "")).replace("\n", " ")[:100]
        print(
            f"{item.get('rerank_rank'):>11} | {float(item.get('rerank_score', 0.0)):.6f} | "
            f"{item.get('initial_rank'):>12} -> {item.get('rerank_rank'):<11} | "
            f"{item.get('page_number')} | {item.get('chunk_id')} | {text}"
        )


def main() -> int:
    args = parse_args()
    query = args.query or SAMPLE_QUERIES[args.domain]
    collection = f"kb_{args.domain}_hierarchical"
    index_path = BACKEND_ROOT / "data" / "bm25_indices" / f"{args.domain}.pkl"
    if not index_path.exists():
        print(f"ERROR: Missing BM25 index: {index_path}", file=sys.stderr)
        return 1

    client = QdrantClient(
        host=os.getenv("QDRANT_HOST", "localhost"),
        port=int(os.getenv("QDRANT_PORT", "6333")),
        api_key=os.getenv("QDRANT_API_KEY") or None,
    )
    try:
        hybrid = HybridRetriever(
            client=client,
            embedder=EmbeddingService(os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3")),
            bm25_index=BM25Index.load(index_path),
            collection_name=collection,
        )
        candidates = hybrid.retrieve(query, top_k=args.candidates, top_candidates=args.candidates)
        print(f"Query: {query}\nDomain: {args.domain}")
        print_stage_one(candidates)

        reranker = RerankerService(os.getenv("RERANKER_MODEL", "BAAI/bge-reranker-large"))
        reranked = reranker.rerank(query, candidates, top_k=args.top_k)
        print(f"\nReranker model: {reranker.model_name}")
        print_stage_two(reranked)

        if reranked:
            parent_id = str(reranked[0].get("parent_id"))
            parent = SQLiteManager().get_node_by_id(parent_id)
            print("\n=== PARENT CONTEXT TOP-1 SAU RE-RANKING ===")
            print(parent["full_text"] if parent else f"Parent not found: {parent_id}")
        return 0
    except Exception as exc:
        print(f"ERROR: reranker test failed: {exc}", file=sys.stderr)
        return 1
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
