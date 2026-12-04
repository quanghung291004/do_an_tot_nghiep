"""Compare Dense, BM25 and RRF Hybrid retrieval for one query."""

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
from app.retrieval.sparse import BM25Index  # noqa: E402

SAMPLE_QUERIES = {
    "phap_luat": "Điều 105 quy định thời giờ làm việc như thế nào?",
    "giao_duc": "Điều 17 xử lý kết quả học tập theo tín chỉ",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare Dense, BM25 and Hybrid RRF retrieval")
    parser.add_argument("--domain", choices=("phap_luat", "giao_duc"), default="phap_luat")
    parser.add_argument("--query")
    parser.add_argument("--top-k", type=int, default=3)
    return parser.parse_args()


def print_table(title: str, rows: list[dict[str, object]], score_key: str) -> None:
    print(f"\n=== {title} ===")
    print("rank | score | page | chunk_id | text")
    print("-" * 120)
    for rank, row in enumerate(rows, start=1):
        text = str(row.get("text", "")).replace("\n", " ")[:90]
        print(f"{rank:>4} | {float(row.get(score_key, 0.0)):.6f} | {row.get('page_number')} | {row.get('chunk_id')} | {text}")


def main() -> int:
    args = parse_args()
    query = args.query or SAMPLE_QUERIES[args.domain]
    collection = f"kb_{args.domain}_hierarchical"
    index_path = BACKEND_ROOT / "data" / "bm25_indices" / f"{args.domain}.pkl"
    if not index_path.exists():
        print(f"ERROR: BM25 index not found: {index_path}. Run build_bm25_indices.py first.", file=sys.stderr)
        return 1

    client = QdrantClient(
        host=os.getenv("QDRANT_HOST", "localhost"),
        port=int(os.getenv("QDRANT_PORT", "6333")),
        api_key=os.getenv("QDRANT_API_KEY") or None,
    )
    try:
        retriever = HybridRetriever(
            client=client,
            embedder=EmbeddingService(os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3")),
            bm25_index=BM25Index.load(index_path),
            collection_name=collection,
        )
        dense = retriever.dense_search(query, top_k=20)[: args.top_k]
        sparse = retriever.sparse_search(query, top_k=20)[: args.top_k]
        hybrid = retriever.retrieve(query, top_k=args.top_k, top_candidates=20)
        print(f"Query: {query}\nDomain: {args.domain}")
        print_table("Dense Only", dense, "dense_score")
        print_table("BM25 Only", sparse, "sparse_score")
        print_table("Hybrid RRF Fusion", hybrid, "rrf_score")

        if hybrid:
            parent = SQLiteManager().get_node_by_id(str(hybrid[0].get("parent_id")))
            print("\n=== Parent Context for Hybrid Top-1 ===")
            print(parent["full_text"] if parent else "Parent not found")
        return 0
    except Exception as exc:
        print(f"ERROR: hybrid search failed: {exc}", file=sys.stderr)
        return 1
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
