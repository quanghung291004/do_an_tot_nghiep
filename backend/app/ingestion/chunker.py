"""Recursive character text splitting for page-level documents."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from uuid import uuid4

from .parser import DocumentPage


@dataclass(frozen=True)
class TextChunk:
    """A retrieval chunk with the required Qdrant payload fields."""

    chunk_id: str
    document_id: str
    filename: str
    domain: str
    page_number: int
    chunk_index: int
    text: str

    @property
    def metadata(self) -> dict[str, object]:
        return {
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "filename": self.filename,
            "domain": self.domain,
            "page_number": self.page_number,
            "chunk_index": self.chunk_index,
        }


class NaiveChunker:
    """Split text recursively, preserving useful natural-language boundaries."""

    def __init__(
        self,
        chunk_size: int = 900,
        chunk_overlap: int = 150,
        separators: tuple[str, ...] = ("\n\n", "\n", ". ", " ", ""),
    ) -> None:
        if chunk_size <= 0 or chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ValueError("Require chunk_size > chunk_overlap >= 0")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.separators = separators

    def split_pages(self, pages: Iterable[DocumentPage]) -> list[TextChunk]:
        chunks: list[TextChunk] = []
        document_chunk_index = 0
        for page in pages:
            page_chunks = self._split_text(page.text, self.separators)
            for chunk_idx, text in enumerate(page_chunks):
                chunks.append(
                    TextChunk(
                        chunk_id=str(uuid4()),
                        document_id=Path(page.source_file).stem,
                        filename=Path(page.source_file).name,
                        domain=page.domain,
                        page_number=page.page_number,
                        chunk_index=document_chunk_index,
                        text=text,
                    )
                )
                document_chunk_index += 1
        return chunks

    def _split_text(self, text: str, separators: tuple[str, ...]) -> list[str]:
        if len(text) <= self.chunk_size:
            return [text]

        separator = separators[-1]
        remaining_separators: tuple[str, ...] = ()
        for index, candidate in enumerate(separators):
            if candidate == "" or candidate in text:
                separator = candidate
                remaining_separators = separators[index + 1 :]
                break

        pieces = list(text) if separator == "" else text.split(separator)
        merged: list[str] = []
        current = ""
        for piece in pieces:
            candidate = piece if not current else current + separator + piece
            if len(candidate) <= self.chunk_size:
                current = candidate
                continue
            if current:
                merged.append(current.strip())
            current = piece

        if current:
            merged.append(current.strip())

        if remaining_separators and any(len(piece) > self.chunk_size for piece in merged):
            recursively_split: list[str] = []
            for piece in merged:
                recursively_split.extend(self._split_text(piece, remaining_separators))
            merged = recursively_split

        return self._add_overlap([piece for piece in merged if piece])

    def _add_overlap(self, chunks: list[str]) -> list[str]:
        if len(chunks) < 2 or self.chunk_overlap == 0:
            return chunks
        overlapped: list[str] = [chunks[0]]
        for chunk in chunks[1:]:
            previous = overlapped[-1]
            overlap = previous[-self.chunk_overlap :]
            overlapped.append((overlap + " " + chunk).strip())
        return overlapped


RecursiveCharacterChunker = NaiveChunker
