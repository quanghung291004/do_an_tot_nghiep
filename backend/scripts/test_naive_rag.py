"""Retrieve top-k chunks from an isolated Qdrant collection."""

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

from app.retrieval.embeddings import EmbeddingService  # noqa: E402


SAMPLE_QUERIES = {
    "phap_luat": "Thời giờ làm việc bình thường của người lao động được quy định như thế nào?",
    "giao_duc": "Sinh viên bị cảnh báo học tập trong những trường hợp nào?",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run naive dense retrieval against Qdrant")
    parser.add_argument("--query", help="Question to retrieve")
    parser.add_argument("--domain", choices=("phap_luat", "giao_duc"), default="phap_luat")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--model-name", default=os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3"))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    query = args.query or SAMPLE_QUERIES[args.domain]
    if not query:
        return 0

    collection_name = os.getenv(
        "COLLECTION_LAW" if args.domain == "phap_luat" else "COLLECTION_EDU"
    )
    if not collection_name:
        print("ERROR: collection is missing from backend/.env", file=sys.stderr)
        return 1

    client = QdrantClient(
        host=os.getenv("QDRANT_HOST", "localhost"),
        port=int(os.getenv("QDRANT_PORT", "6333")),
        api_key=os.getenv("QDRANT_API_KEY") or None,
    )
    try:
        vector = EmbeddingService(args.model_name).embed_query(query)
        results = client.search(
            collection_name=collection_name,
            query_vector=vector,
            limit=args.top_k,
            with_payload=True,
        )
        print(f"\nCollection: {collection_name}")
        print(f"Query: {query}\n")
        for rank, result in enumerate(results, start=1):
            payload = result.payload or {}
            text = str(payload.get("text", "")).replace("\n", " ")
            print(
                f"[{rank}] score={result.score:.4f} "
                f"document_id={payload.get('document_id')} "
                f"page_number={payload.get('page_number')} "
                f"chunk_index={payload.get('chunk_index')}"
            )
            print(f"    {text[:400]}{'...' if len(text) > 400 else ''}")
        return 0
    except Exception as exc:
        print(f"ERROR: retrieval failed: {exc}", file=sys.stderr)
        return 1
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
