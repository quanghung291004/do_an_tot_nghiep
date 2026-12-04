"""Build Vietnamese BM25 pickle indices from hierarchical Qdrant children."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from qdrant_client import QdrantClient

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_ROOT))
load_dotenv(BACKEND_ROOT / ".env")

from app.retrieval.sparse import BM25Index  # noqa: E402

DOMAINS = {
    "phap_luat": "kb_phap_luat_hierarchical",
    "giao_duc": "kb_giao_duc_hierarchical",
}
INDEX_DIR = BACKEND_ROOT / "data" / "bm25_indices"


def get_client() -> QdrantClient:
    return QdrantClient(
        host=os.getenv("QDRANT_HOST", "localhost"),
        port=int(os.getenv("QDRANT_PORT", "6333")),
        api_key=os.getenv("QDRANT_API_KEY") or None,
    )


def scroll_chunks(client: QdrantClient, collection_name: str) -> list[dict[str, object]]:
    chunks: list[dict[str, object]] = []
    offset = None
    while True:
        points, offset = client.scroll(
            collection_name=collection_name,
            limit=256,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )
        chunks.extend(dict(point.payload or {}) for point in points)
        if offset is None:
            return chunks


def main() -> int:
    client = get_client()
    try:
        INDEX_DIR.mkdir(parents=True, exist_ok=True)
        for domain, collection in DOMAINS.items():
            chunks = scroll_chunks(client, collection)
            index = BM25Index()
            index.build(chunks)
            filepath = INDEX_DIR / f"{domain}.pkl"
            index.save(filepath)
            print(f"{domain}: indexed {len(chunks)} child chunks -> {filepath}")
        return 0
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
