"""PDF text extraction with page-level source metadata."""

from __future__ import annotations

from pathlib import Path
from dataclasses import dataclass

import pymupdf


@dataclass(frozen=True)
class DocumentPage:
    """Text and metadata extracted from one PDF page."""

    page_number: int
    text: str
    source_file: str
    domain: str
    total_pages: int

    @property
    def metadata(self) -> dict[str, object]:
        """Return the payload shape consumed by ingestion components."""
        return {
            "document_id": Path(self.source_file).stem,
            "filename": Path(self.source_file).name,
            "domain": self.domain,
            "page_number": self.page_number,
            "total_pages": self.total_pages,
            "source_path": self.source_file,
        }


PageDocument = DocumentPage


class PDFParser:
    """Parse text-based PDFs page by page with normalized whitespace."""

    def parse_pdf(self, file_path: str | Path, domain: str) -> list[DocumentPage]:
        return parse_pdf(file_path, domain)


def parse_pdf(file_path: str | Path, domain: str) -> list[DocumentPage]:
    """Extract non-empty pages from a PDF and attach stable source metadata."""
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"PDF not found: {path}")
    if path.suffix.lower() != ".pdf":
        raise ValueError(f"Expected a PDF file, got: {path.name}")

    document_id = path.stem
    pages: list[DocumentPage] = []
    with pymupdf.open(path) as pdf:
        for page_index, page in enumerate(pdf):
            text = "\n".join(
                " ".join(line.split())
                for line in page.get_text("text").splitlines()
                if line.strip()
            )
            if not text:
                continue
            pages.append(
                DocumentPage(
                    page_number=page_index + 1,
                    text=text,
                    source_file=str(path),
                    domain=domain,
                    total_pages=len(pdf),
                )
            )
    return pages
