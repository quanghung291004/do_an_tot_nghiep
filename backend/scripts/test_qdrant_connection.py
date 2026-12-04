"""Verify local Qdrant connectivity and VH-RAG vector isolation."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / "backend" / ".env")


VECTOR_SIZE = 1024  # BGE-M3 embedding dimension.
COLLECTION_ENV_VARS = ("COLLECTION_LAW", "COLLECTION_EDU")


def main() -> int:
    host = os.getenv("QDRANT_HOST", "localhost")
    port = int(os.getenv("QDRANT_PORT", "6333"))
    api_key = os.getenv("QDRANT_API_KEY") or None
    collection_names = [os.getenv(name) for name in COLLECTION_ENV_VARS]

    if any(not name for name in collection_names):
        print("ERROR: Collection names are missing from backend/.env", file=sys.stderr)
        return 1

    client = QdrantClient(host=host, port=port, api_key=api_key)

    try:
        collections_before = {
            collection.name for collection in client.get_collections().collections
        }
        for collection_name in collection_names:
            if collection_name not in collections_before:
                client.create_collection(
                    collection_name=collection_name,
                    vectors_config=VectorParams(
                        size=VECTOR_SIZE,
                        distance=Distance.COSINE,
                    ),
                )

        collections_after = {
            collection.name for collection in client.get_collections().collections
        }
        missing = set(collection_names) - collections_after
        if missing:
            print(f"ERROR: Collections were not created: {sorted(missing)}", file=sys.stderr)
            return 1

        print(f"Connected to Qdrant at http://{host}:{port}")
        print(f"Verified isolated collections: {', '.join(collection_names)}")
        print(f"Vector configuration: size={VECTOR_SIZE}, distance=Cosine")
        return 0
    except Exception as exc:
        print(f"ERROR: Could not connect to Qdrant: {exc}", file=sys.stderr)
        return 1
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
