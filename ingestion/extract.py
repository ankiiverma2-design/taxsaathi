"""Stage 2 - EXTRACT: raw HTML/PDF -> clean, structured text.

Handles the messy realities of Indian tax documents:
  - table-heavy PDFs (rate schedules, TDS rates)  -> keep as markdown tables
  - amendment language ("in section X, after clause (b)...")  -> preserve context
  - section/sub-section/clause numbering  -> captured as structure

This is a scaffold showing the intended interface. PDF/HTML parsing requires
`unstructured` / `pdfplumber` / `camelot` / `beautifulsoup4`, run in your own env.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ExtractedUnit:
    """A structural unit of a document prior to chunking."""

    source_id: str
    law: str
    doc_type: str
    section: str = ""
    clause: str = ""
    title: str = ""
    text: str = ""
    source_url: str = ""
    jurisdiction: str = "central"
    effective_date: str = ""
    language: str = "en"
    tables_markdown: list[str] = field(default_factory=list)


def extract_html(raw: bytes, source_meta: dict) -> list[ExtractedUnit]:  # pragma: no cover
    """Parse an HTML act/rules page into ExtractedUnits (one per section)."""
    from bs4 import BeautifulSoup  # noqa: F401

    raise NotImplementedError(
        "Implement HTML section splitting for the target portal layout. "
        "Use the seed corpus for development in the meantime."
    )


def extract_pdf(path: str, source_meta: dict) -> list[ExtractedUnit]:  # pragma: no cover
    """Extract text + tables from a PDF notification/schedule."""
    import pdfplumber  # noqa: F401

    raise NotImplementedError(
        "Implement PDF extraction (pdfplumber for text, camelot for tables). "
        "Keep column headers with each table row group."
    )
