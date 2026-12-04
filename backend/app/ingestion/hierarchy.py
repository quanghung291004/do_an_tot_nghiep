"""Structure-aware Parent-Child parsing for Vietnamese documents."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from .parser import DocumentPage


CHAPTER_PATTERN = re.compile(r"^(Chương\s+[IVXLCDM\d]+[\.:\s\-–—]+[^\n]+)", re.IGNORECASE)
ARTICLE_PATTERN = re.compile(r"^(Điều\s+\d+[\.:]\s*[^\n]+)", re.IGNORECASE)
CLAUSE_PATTERN = re.compile(r"^(\d+[\.\)]\s+[^\n]+)")


@dataclass(frozen=True)
class ParentNode:
    node_id: str
    document_id: str
    chapter: str | None
    title: str
    full_text: str
    page_start: int
    page_end: int

    def to_dict(self) -> dict[str, object]:
        return {
            "node_id": self.node_id,
            "document_id": self.document_id,
            "chapter": self.chapter,
            "title": self.title,
            "full_text": self.full_text,
            "page_start": self.page_start,
            "page_end": self.page_end,
        }


@dataclass(frozen=True)
class ChildChunk:
    chunk_id: str
    parent_id: str
    document_id: str
    domain: str
    page_number: int
    text: str

    def to_payload(self) -> dict[str, object]:
        return {
            "chunk_id": self.chunk_id,
            "parent_id": self.parent_id,
            "document_id": self.document_id,
            "domain": self.domain,
            "page_number": self.page_number,
            "text": self.text,
        }


class HierarchicalParser:
    """Detect chapters, articles and clauses, producing Parent and Child nodes."""

    def __init__(self, paragraph_chunk_size: int = 500) -> None:
        self.paragraph_chunk_size = paragraph_chunk_size

    def parse_document(
        self, pages: list[DocumentPage]
    ) -> tuple[list[ParentNode], list[ChildChunk]]:
        if not pages:
            return [], []

        document_id = Path(pages[0].source_file).stem
        domain = pages[0].domain
        lines: list[tuple[str, int]] = [
            (line.strip(), page.page_number)
            for page in pages
            for line in page.text.splitlines()
            if line.strip()
        ]
        parents: list[ParentNode] = []
        current_chapter: str | None = None
        current_title: str | None = None
        current_start = 0
        current_lines: list[tuple[str, int]] = []

        def flush_parent() -> None:
            nonlocal current_title, current_lines
            if not current_title or not current_lines:
                current_title = None
                current_lines = []
                return
            page_start = current_start
            page_end = current_lines[-1][1]
            node_id = f"{document_id}:dieu_{self._article_number(current_title)}"
            full_text = "\n".join(text for text, _ in current_lines)
            parents.append(
                ParentNode(
                    node_id=node_id,
                    document_id=document_id,
                    chapter=current_chapter,
                    title=current_title,
                    full_text=full_text,
                    page_start=page_start,
                    page_end=page_end,
                )
            )
            current_title = None
            current_lines = []

        for line, page_number in lines:
            chapter_match = CHAPTER_PATTERN.match(line)
            if chapter_match:
                current_chapter = chapter_match.group(1).strip()
                if current_title:
                    current_lines.append((line, page_number))
                continue

            article_match = ARTICLE_PATTERN.match(line)
            if article_match:
                flush_parent()
                current_title = article_match.group(1).strip()
                current_start = page_number
                current_lines = [(current_title, page_number)]
                continue

            if current_title:
                current_lines.append((line, page_number))

        flush_parent()

        children: list[ChildChunk] = []
        for parent in parents:
            body_lines = parent.full_text.splitlines()[1:]
            body = "\n".join(body_lines).strip()
            parts = self._split_clauses(body)
            for part in parts:
                text = f"[{parent.title}] {part.strip()}"
                page_number = self._page_for_text(parent, part, pages)
                children.append(
                    ChildChunk(
                        chunk_id=str(uuid4()),
                        parent_id=parent.node_id,
                        document_id=document_id,
                        domain=domain,
                        page_number=page_number,
                        text=text,
                    )
                )
        return parents, children

    def _split_clauses(self, body: str) -> list[str]:
        if not body:
            return []
        matches = list(CLAUSE_PATTERN.finditer(body, re.MULTILINE))
        if matches:
            parts = [
                body[start:end].strip()
                for start, end in zip(
                    (match.start() for match in matches),
                    [match.start() for match in matches[1:]] + [len(body)],
                )
            ]
            return [part for part in parts if part]
        return [body[index : index + self.paragraph_chunk_size].strip() for index in range(0, len(body), self.paragraph_chunk_size)]

    @staticmethod
    def _article_number(title: str) -> str:
        match = re.search(r"Điều\s+(\d+)", title, re.IGNORECASE)
        return match.group(1) if match else str(uuid4())

    @staticmethod
    def _page_for_text(parent: ParentNode, text: str, pages: list[DocumentPage]) -> int:
        for page in pages:
            if text[:80].strip() and text[:80].strip() in page.text:
                return page.page_number
        return parent.page_start
