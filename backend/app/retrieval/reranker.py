"""Cross-Encoder re-ranking for the second retrieval stage."""

from __future__ import annotations

import math
import os
from collections.abc import Sequence
from typing import Any

from sentence_transformers import CrossEncoder

EXP_LIMIT = 60.0


class RerankerService:
    """Score query/chunk pairs with a Cross-Encoder, offline-first with online fallback."""

    def __init__(
        self, model_name: str = "BAAI/bge-reranker-large", device: str | None = None
    ) -> None:
        self.requested_model_name = model_name
        self.model_name = model_name
        self.device = device or os.getenv("RERANKER_DEVICE", "cpu")
        self._model: CrossEncoder | None = None

    @property
    def model(self) -> CrossEncoder:
        if self._model is not None:
            return self._model

        # Đảm bảo bỏ trạng thái ép offline của huggingface_hub nếu có
        os.environ.pop("HF_HUB_OFFLINE", None)
        try:
            import huggingface_hub.constants
            huggingface_hub.constants.HF_HUB_OFFLINE = False
        except ImportError:
            pass

        candidates = [self.model_name]
        if self.model_name == "BAAI/bge-reranker-large":
            candidates.append("BAAI/bge-reranker-base")

        errors: list[str] = []
        # 1. Thử nạp từ cache cục bộ trước (offline-first)
        for candidate in candidates:
            try:
                self._model = CrossEncoder(
                    candidate, device=self.device, local_files_only=True
                )
                self.model_name = candidate
                return self._model
            except Exception as exc:
                errors.append(f"{candidate} offline: {exc}")

        # 2. Nếu chưa có trong cache, tự động tải online
        for candidate in candidates:
            try:
                print(f"Đang tải mô hình Re-ranker '{candidate}' từ Hugging Face...")
                self._model = CrossEncoder(
                    candidate, device=self.device, local_files_only=False
                )
                self.model_name = candidate
                return self._model
            except Exception as exc:
                errors.append(f"{candidate} online: {exc}")

        raise RuntimeError("Unable to load a Cross-Encoder model: " + " | ".join(errors))

    @staticmethod
    def _sigmoid(value: float) -> float:
        value = max(min(value, EXP_LIMIT), -EXP_LIMIT)
        return 1.0 / (1.0 + math.exp(-value))

    def rerank(
        self,
        query: str,
        chunks: Sequence[dict[str, Any]],
        top_k: int = 3,
    ) -> list[dict[str, Any]]:
        if not chunks:
            return []
        if top_k <= 0:
            return []

        pairs = [[query, str(chunk.get("text", ""))] for chunk in chunks]
        scores = self.model.predict(pairs)
        ranked: list[dict[str, Any]] = []
        for initial_rank, (chunk, score) in enumerate(zip(chunks, scores, strict=True), start=1):
            item = dict(chunk)
            item["initial_rank"] = initial_rank
            item["rerank_score"] = self._sigmoid(float(score))
            ranked.append(item)

        ranked.sort(key=lambda item: item["rerank_score"], reverse=True)
        for rerank_rank, item in enumerate(ranked[:top_k], start=1):
            item["rerank_rank"] = rerank_rank
        return ranked[:top_k]
