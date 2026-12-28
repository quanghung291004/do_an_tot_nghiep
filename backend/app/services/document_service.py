from __future__ import annotations

import os
from pathlib import Path
from threading import Lock
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)

from app.db.sqlite_manager import SQLiteManager
from app.ingestion.hierarchy import HierarchicalParser
from app.ingestion.parser import parse_pdf
from app.retrieval.embeddings import EmbeddingService
from app.retrieval.sparse import BM25Index

PROJECT_ROOT = Path(__file__).resolve().parents[3]
UPLOAD_ROOT = PROJECT_ROOT / "data" / "uploads"
BM25_ROOT = PROJECT_ROOT / "backend" / "data" / "bm25_indices"


class DocumentService:
    _bm25_lock = Lock()

    def __init__(self, client: QdrantClient, db: SQLiteManager) -> None:
        self.client = client
        self.db = db

    @staticmethod
    def collection(domain: str) -> str:
        key = "COLLECTION_LAW" if domain == "phap_luat" else "COLLECTION_EDU"
        return f"{os.getenv(key, f'kb_{domain}')}_hierarchical"

    def save_upload(
        self,
        filename: str,
        domain: str,
        content: bytes,
        *,
        access_labels: list[str] | None = None,
    ) -> tuple[str, Path]:
        safe_name = Path(filename).name.strip()
        if not safe_name or not safe_name.lower().endswith(".pdf"):
            raise ValueError("Chỉ hỗ trợ tài liệu PDF")
        document_id = Path(safe_name).stem
        destination = UPLOAD_ROOT / domain / safe_name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
        self.db.upsert_document(
            document_id, safe_name, domain, 0, access_labels=access_labels
        )
        self.db.update_document_status(
            document_id, "processing", file_path=str(destination)
        )
        return document_id, destination

    def index_document(
        self,
        document_id: str,
        domain: str,
        file_path: Path,
        *,
        access_labels: list[str] | None = None,
    ) -> None:
        try:
            pages = parse_pdf(file_path, domain)
            parents, children = HierarchicalParser().parse_document(pages)
            # Only replace parsed nodes so document metadata, access labels, and trash state are preserved.
            self.db.delete_document_nodes(document_id)
            self.db.upsert_document(
                document_id,
                file_path.name,
                domain,
                pages[0].total_pages,
                access_labels=access_labels,
            )
            self.db.update_document_status(
                document_id, "processing", file_path=str(file_path)
            )
            self.db.upsert_nodes([parent.to_dict() for parent in parents])

            collection = self.collection(domain)
            existing = {item.name for item in self.client.get_collections().collections}
            if collection not in existing:
                self.client.create_collection(
                    collection_name=collection,
                    vectors_config=VectorParams(size=1024, distance=Distance.COSINE),
                )
            else:
                self.client.delete(
                    collection_name=collection,
                    points_selector=Filter(
                        must=[
                            FieldCondition(
                                key="document_id",
                                match=MatchValue(value=document_id),
                            )
                        ]
                    ),
                    wait=True,
                )

            embedder = EmbeddingService()
            vectors = embedder.embed_texts(
                [child.text for child in children], batch_size=16
            )
            points = [
                PointStruct(
                    id=str(uuid5(NAMESPACE_URL, f"{child.parent_id}:{child.chunk_id}")),
                    vector=vector,
                    payload=child.to_payload(),
                )
                for child, vector in zip(children, vectors, strict=True)
            ]
            for start in range(0, len(points), 64):
                self.client.upsert(
                    collection_name=collection,
                    points=points[start : start + 64],
                    wait=True,
                )
            self._rebuild_bm25(domain, document_id, children)
            self.db.update_document_status(
                document_id, "ready", file_path=str(file_path)
            )
        except Exception as exc:
            self.db.update_document_status(
                document_id, "error", file_path=str(file_path)
            )
            raise RuntimeError(
                f"Không thể lập chỉ mục {file_path.name}: {exc}"
            ) from exc

    def delete_document(self, document_id: str) -> None:
        document = self.db.get_document_by_id(document_id)
        if not document:
            raise KeyError(document_id)
        document_filter = Filter(
            must=[
                FieldCondition(key="document_id", match=MatchValue(value=document_id))
            ]
        )
        self.client.delete(
            collection_name=self.collection(str(document["domain"])),
            points_selector=document_filter,
            wait=True,
        )
        self.db.delete_document(document_id)
        file_path = Path(str(document.get("file_path") or ""))
        if file_path.is_file() and UPLOAD_ROOT in file_path.resolve().parents:
            file_path.unlink()
        self._rebuild_bm25(str(document["domain"]), document_id, [])

    @staticmethod
    def source_path(document: dict[str, object]) -> Path | None:
        direct = Path(str(document.get("file_path") or ""))
        if direct.is_file():
            return direct
        for root in (PROJECT_ROOT / "data" / "raw_documents", UPLOAD_ROOT):
            matches = list(root.rglob(str(document["filename"])))
            if matches:
                return matches[0]
        return None

    def _rebuild_bm25(
        self, domain: str, document_id: str, children: list[object]
    ) -> None:
        with self._bm25_lock:
            path = BM25_ROOT / f"{domain}.pkl"
            chunks: list[dict[str, object]] = []
            if path.exists():
                current = BM25Index.load(path)
                chunks = [
                    chunk
                    for chunk in current.chunks
                    if chunk.get("document_id") != document_id
                ]
            chunks.extend(child.to_payload() for child in children)  # type: ignore[attr-defined]
            index = BM25Index()
            index.build(chunks)
            index.save(path)
