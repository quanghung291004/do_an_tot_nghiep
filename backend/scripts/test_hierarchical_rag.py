"""Verify Small-to-Big retrieval: Child vector -> SQLite Parent Context."""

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

SAMPLE_QUERIES = {
    "phap_luat": "Thời giờ làm việc bình thường của người lao động",
    "giao_duc": "Sinh viên bị cảnh báo học tập trong những trường hợp nào?",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Test VH-RAG Small-to-Big retrieval")
    parser.add_argument("--domain", choices=("phap_luat", "giao_duc"), default="phap_luat")
    parser.add_argument("--query")
    parser.add_argument("--top-k", type=int, default=1)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    query = args.query or SAMPLE_QUERIES[args.domain]
    collection = f"kb_{args.domain}_hierarchical"
    client = QdrantClient(
        host=os.getenv("QDRANT_HOST", "localhost"),
        port=int(os.getenv("QDRANT_PORT", "6333")),
        api_key=os.getenv("QDRANT_API_KEY") or None,
    )
    try:
        vector = EmbeddingService(os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3")).embed_query(query)
        results = client.search(collection_name=collection, query_vector=vector, limit=args.top_k, with_payload=True)
        if not results:
            print("Không tìm thấy Child Chunk.")
            return 0
        db = SQLiteManager()
        for result in results:
            payload = result.payload or {}
            parent_id = str(payload["parent_id"])
            parent = db.get_node_by_id(parent_id)
            print(f"Query: {query}")
            print(f"Score cosine: {result.score:.4f}")
            print("\n[Child Chunk tìm thấy]")
            print(f"chunk_id={payload.get('chunk_id')} parent_id={parent_id} page={payload.get('page_number')}")
            print(str(payload.get("text", "")))
            print("\n[Parent Context từ SQLite]")
            if parent is None:
                print(f"ERROR: Parent node not found: {parent_id}")
                return 1
            print(f"node_id={parent['node_id']} pages={parent['page_start']}-{parent['page_end']}")
            print(parent["full_text"])
        return 0
    except Exception as exc:
        print(f"ERROR: hierarchical retrieval failed: {exc}", file=sys.stderr)
        return 1
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
