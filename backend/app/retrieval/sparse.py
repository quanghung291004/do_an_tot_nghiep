"""Vietnamese BM25 sparse retrieval for hierarchical child chunks."""

from __future__ import annotations

import pickle
from pathlib import Path
from typing import Any

import underthesea
from rank_bm25 import BM25Okapi


def tokenize_vietnamese(text: str) -> list[str]:
    """Lowercase and word-segment Vietnamese text for BM25."""
    tokenized = underthesea.word_tokenize(text.lower(), format="text")
    return [token for token in tokenized.split() if token.isalnum() or "_" in token]


class BM25Index:
    """BM25Okapi index with payloads kept parallel to the tokenized corpus."""

    def __init__(self) -> None:
        self.chunks: list[dict[str, Any]] = []
        self.tokenized_corpus: list[list[str]] = []
        self._bm25: BM25Okapi | None = None

    def build(self, chunks: list[dict[str, Any]]) -> None:
        self.chunks = [dict(chunk) for chunk in chunks]
        self.tokenized_corpus = [
            tokenize_vietnamese(str(chunk.get("text", ""))) for chunk in self.chunks
        ]
        self._bm25 = BM25Okapi(self.tokenized_corpus) if self.tokenized_corpus else None

    def save(self, filepath: Path) -> None:
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with filepath.open("wb") as handle:
            pickle.dump(
                {
                    "chunks": self.chunks,
                    "tokenized_corpus": self.tokenized_corpus,
                },
                handle,
                protocol=pickle.HIGHEST_PROTOCOL,
            )

    @classmethod
    def load(cls, filepath: Path) -> "BM25Index":
        with filepath.open("rb") as handle:
            data = pickle.load(handle)
        index = cls()
        index.chunks = data["chunks"]
        index.tokenized_corpus = data["tokenized_corpus"]
        index._bm25 = (
            BM25Okapi(index.tokenized_corpus) if index.tokenized_corpus else None
        )
        return index

    def search(
        self,
        query: str,
        top_k: int = 10,
        *,
        allowed_doc_ids: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        if self._bm25 is None:
            return []
        if allowed_doc_ids is not None and not allowed_doc_ids:
            return []
        query_tokens = tokenize_vietnamese(query)
        if not query_tokens:
            return []
        scores = self._bm25.get_scores(query_tokens)
        ranked_indexes = sorted(
            range(len(scores)), key=lambda index: scores[index], reverse=True
        )
        results: list[dict[str, Any]] = []
        for index in ranked_indexes:
            score = float(scores[index])
            if score <= 0 or len(results) >= top_k:
                break
            chunk = self.chunks[index]
            if allowed_doc_ids is not None and str(chunk.get("document_id", "")) not in allowed_doc_ids:
                continue
            result = dict(chunk)
            result.update({"sparse_rank": len(results) + 1, "sparse_score": score})
            results.append(result)
        return results
