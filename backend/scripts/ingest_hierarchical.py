"""Ingest hierarchical Parent nodes into SQLite and Child chunks into Qdrant."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from dotenv import load_dotenv
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_ROOT))
load_dotenv(BACKEND_ROOT / ".env")

from app.db.sqlite_manager import SQLiteManager  # noqa: E402
from app.ingestion.hierarchy import HierarchicalParser  # noqa: E402
from app.ingestion.parser import parse_pdf  # noqa: E402
from app.retrieval.embeddings import EmbeddingService  # noqa: E402

VECTOR_SIZE = 1024
BATCH_SIZE = 64
SOURCES = (
    (PROJECT_ROOT / "data/raw_documents/phap_luat/bo_luat_lao_dong_2019.pdf", "phap_luat", "kb_phap_luat_hierarchical"),
    (PROJECT_ROOT / "data/raw_documents/giao_duc/quy_che_dao_tao_dai_hoc_phenikaa_2026.pdf", "giao_duc", "kb_giao_duc_hierarchical"),
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ingest VH-RAG hierarchical Parent-Child data")
    parser.add_argument("--reset", action="store_true", help="Reset hierarchical Qdrant collections and SQLite rows")
    return parser.parse_args()


def get_client() -> QdrantClient:
    return QdrantClient(
        host=os.getenv("QDRANT_HOST", "localhost"),
        port=int(os.getenv("QDRANT_PORT", "6333")),
        api_key=os.getenv("QDRANT_API_KEY") or None,
    )


def ensure_collection(client: QdrantClient, name: str, reset: bool) -> None:
    existing = {item.name for item in client.get_collections().collections}
    if reset and name in existing:
        client.delete_collection(collection_name=name)
        existing.remove(name)
    if name not in existing:
        client.create_collection(
            collection_name=name,
            vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
        )


def main() -> int:
    args = parse_args()
    db = SQLiteManager()
    parser = HierarchicalParser()
    embedder = EmbeddingService(os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3"))
    client = get_client()
    try:
        total_children = 0
        for pdf_path, domain, collection in SOURCES:
            pages = parse_pdf(pdf_path, domain)
            parents, children = parser.parse_document(pages)
            document_id = pdf_path.stem
            if args.reset:
                db.delete_document(document_id)
            db.upsert_document(document_id, pdf_path.name, domain, pages[0].total_pages)
            db.upsert_nodes([parent.to_dict() for parent in parents])
            ensure_collection(client, collection, args.reset)

            for start in range(0, len(children), BATCH_SIZE):
                batch = children[start : start + BATCH_SIZE]
                vectors = embedder.embed_texts([child.text for child in batch], batch_size=16)
                points = []
                for child, vector in zip(batch, vectors, strict=True):
                    point_id = str(uuid5(NAMESPACE_URL, f"{child.parent_id}:{child.chunk_id}"))
                    points.append(PointStruct(id=point_id, vector=vector, payload=child.to_payload()))
                client.upsert(collection_name=collection, points=points, wait=True)

            total_children += len(children)
            print(f"{domain}: parents={len(parents)}, children={len(children)}, collection={collection}")
        print(f"Hierarchical ingestion completed: parents stored in SQLite, children={total_children}")
        return 0
    except Exception as exc:
        print(f"ERROR: hierarchical ingestion failed: {exc}", file=sys.stderr)
        return 1
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
