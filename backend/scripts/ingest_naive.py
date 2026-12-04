"""Ingest the two clean sample PDFs into isolated Qdrant collections."""

from __future__ import annotations

import os
import sys
import argparse
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from dotenv import load_dotenv
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_ROOT))
load_dotenv(BACKEND_ROOT / ".env")

from app.ingestion.chunker import NaiveChunker  # noqa: E402
from app.ingestion.parser import parse_pdf  # noqa: E402
from app.retrieval.embeddings import EmbeddingService  # noqa: E402


VECTOR_SIZE = 1024
BATCH_SIZE = 64
SOURCES = (
    (
        PROJECT_ROOT / "data/raw_documents/phap_luat/bo_luat_lao_dong_2019.pdf",
        "phap_luat",
        "COLLECTION_LAW",
    ),
    (
        PROJECT_ROOT / "data/raw_documents/giao_duc/quy_che_dao_tao_dai_hoc_phenikaa_2026.pdf",
        "giao_duc",
        "COLLECTION_EDU",
    ),
)


def get_client() -> QdrantClient:
    return QdrantClient(
        host=os.getenv("QDRANT_HOST", "localhost"),
        port=int(os.getenv("QDRANT_PORT", "6333")),
        api_key=os.getenv("QDRANT_API_KEY") or None,
    )


def ensure_collection(client: QdrantClient, collection_name: str) -> None:
    collections = {item.name for item in client.get_collections().collections}
    if collection_name not in collections:
        client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ingest the VH-RAG sample PDFs")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete and recreate the two target collections before ingestion",
    )
    return parser.parse_args()


def ingest_source(
    client: QdrantClient,
    embedder: EmbeddingService,
    chunker: NaiveChunker,
    pdf_path: Path,
    domain: str,
    collection_name: str,
) -> int:
    pages = parse_pdf(pdf_path, domain)
    chunks = chunker.split_pages(pages)
    print(f"{pdf_path.name}: {len(pages)} pages -> {len(chunks)} chunks")

    for start in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[start : start + BATCH_SIZE]
        vectors = embedder.embed_texts([chunk.text for chunk in batch], batch_size=16)
        if vectors and len(vectors[0]) != VECTOR_SIZE:
            raise ValueError(
                f"Embedding dimension {len(vectors[0])} does not match Qdrant size {VECTOR_SIZE}"
            )

        points = []
        for chunk, vector in zip(batch, vectors, strict=True):
            metadata = dict(chunk.metadata)
            point_id = str(
                uuid5(
                    NAMESPACE_URL,
                    f"{metadata['document_id']}:{metadata['chunk_index']}",
                )
            )
            points.append(PointStruct(id=point_id, vector=vector, payload={**metadata, "text": chunk.text}))

        client.upsert(collection_name=collection_name, points=points, wait=True)
        print(f"  upserted {min(start + BATCH_SIZE, len(chunks))}/{len(chunks)}")
    return len(chunks)


def main() -> int:
    args = parse_args()
    model_name = os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3")
    embedder = EmbeddingService(model_name=model_name)
    chunker = NaiveChunker(chunk_size=900, chunk_overlap=150)
    client = get_client()
    total = 0

    try:
        for pdf_path, domain, collection_env in SOURCES:
            collection_name = os.getenv(collection_env)
            if not collection_name:
                raise ValueError(f"Missing {collection_env} in backend/.env")
            if args.reset and collection_name in {
                item.name for item in client.get_collections().collections
            }:
                client.delete_collection(collection_name=collection_name)
            ensure_collection(client, collection_name)
            count = ingest_source(client, embedder, chunker, pdf_path, domain, collection_name)
            total += count
            print(f"Collection {collection_name}: {count} chunks stored")
        print(f"Ingestion completed: {total} chunks across {len(SOURCES)} collections")
        return 0
    except Exception as exc:
        print(f"ERROR: ingestion failed: {exc}", file=sys.stderr)
        return 1
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
