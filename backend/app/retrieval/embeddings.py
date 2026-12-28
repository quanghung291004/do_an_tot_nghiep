"""Sentence-transformers embedding service for VH-RAG."""

from __future__ import annotations

import os
from collections.abc import Sequence

os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

from sentence_transformers import SentenceTransformer


class EmbeddingService:
    """Lazy BGE-M3 wrapper that returns normalized 1024-dimensional vectors."""

    def __init__(
        self,
        model_name: str = "BAAI/bge-m3",
        local_files_only: bool | None = None,
        device: str | None = None,
    ) -> None:
        self.model_name = model_name
        self.local_files_only = local_files_only
        self.device = device or os.getenv("EMBEDDING_DEVICE", "cpu")
        self._model: SentenceTransformer | None = None

    @property
    def model(self) -> SentenceTransformer:
        if self._model is None:
            token = os.getenv("HF_TOKEN") or None
            # Thử nạp offline từ cache cục bộ để loại bỏ cảnh báo HF và tăng tốc độ khởi động
            if self.local_files_only is not False:
                try:
                    self._model = SentenceTransformer(
                        self.model_name,
                        device=self.device,
                        local_files_only=True,
                        token=token,
                    )
                    return self._model
                except Exception:
                    pass

            self._model = SentenceTransformer(
                self.model_name,
                local_files_only=False,
                token=token,
            )
        return self._model

    def embed_texts(self, texts: Sequence[str], batch_size: int = 16) -> list[list[float]]:
        if not texts:
            return []
        vectors = self.model.encode(
            list(texts),
            batch_size=batch_size,
            normalize_embeddings=True,
            show_progress_bar=len(texts) > 1,
        )
        return vectors.tolist()

    def embed_documents(self, texts: Sequence[str], batch_size: int = 16) -> list[list[float]]:
        """Backward-compatible alias for the public embed_texts API."""
        return self.embed_texts(texts, batch_size=batch_size)

    def embed_query(self, text: str) -> list[float]:
        if not text.strip():
            raise ValueError("Query must not be empty")
        vector = self.model.encode([text], normalize_embeddings=True)
        return vector[0].tolist()
