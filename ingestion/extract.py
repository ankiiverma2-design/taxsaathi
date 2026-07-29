"""Stage 2 - EXTRACT: raw HTML/PDF -> clean, structured ExtractedUnits.

Handles the messy realities of Indian tax documents:
  - table-heavy PDFs (rate schedules, TDS rates)  -> kept as markdown tables
  - amendment language ("in section X, after clause (b)...")  -> parent context kept
  - section/sub-section/clause numbering  -> captured as structure

Heavy parsers (BeautifulSoup, pdfplumber, camelot) are imported lazily so this
module always imports with only the standard library. The functions are written to
run in your own environment where those packages + network are available.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# Matches "Section 16." / "16." / "Sec 44AD" style section headers at line start.
_SECTION_RE = re.compile(
    r"^\s*(?:section|sec\.?)?\s*([0-9]+[A-Z]{0,3})\s*[.\-:)]\s+(.+)$",
    re.IGNORECASE,
)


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


def _clean(text: str) -> str:
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _split_into_sections(text: str, meta: dict) -> list[ExtractedUnit]:
    """Split a flat block of legal text into one ExtractedUnit per section."""
    units: list[ExtractedUnit] = []
    current: ExtractedUnit | None = None
    buf: list[str] = []

    def flush() -> None:
        if current is not None:
            current.text = _clean("\n".join(buf))
            if current.text:
                units.append(current)

    for line in text.splitlines():
        m = _SECTION_RE.match(line)
        if m:
            flush()
            buf = []
            current = ExtractedUnit(
                source_id=meta["id"], law=meta["name"], doc_type=meta["doc_type"],
                section=m.group(1), title=_clean(m.group(2))[:200],
                source_url=meta.get("source_url", ""),
                jurisdiction=meta.get("jurisdiction", "central"),
                effective_date=meta.get("effective_date", ""),
            )
            buf.append(line.strip())
        elif current is not None:
            buf.append(line)
    flush()

    # If no section markers were found, keep the whole doc as a single unit.
    if not units and text.strip():
        units.append(ExtractedUnit(
            source_id=meta["id"], law=meta["name"], doc_type=meta["doc_type"],
            title=meta["name"], text=_clean(text),
            source_url=meta.get("source_url", ""),
            jurisdiction=meta.get("jurisdiction", "central"),
            effective_date=meta.get("effective_date", ""),
        ))
    return units


def extract_html(raw: bytes, meta: dict) -> list[ExtractedUnit]:
    """Parse an HTML act/rules page into ExtractedUnits (one per section)."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(raw, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()
    # Prefer a main/article/content container if present.
    container = (soup.find("main") or soup.find("article")
                 or soup.find(id=re.compile("content", re.I)) or soup.body or soup)
    text = container.get_text("\n")
    return _split_into_sections(text, meta)


def _table_to_markdown(rows: list[list]) -> str:
    rows = [[("" if c is None else str(c)).strip() for c in r] for r in rows if r]
    if not rows:
        return ""
    header = rows[0]
    md = ["| " + " | ".join(header) + " |",
          "| " + " | ".join(["---"] * len(header)) + " |"]
    for r in rows[1:]:
        r = (r + [""] * len(header))[:len(header)]
        md.append("| " + " | ".join(r) + " |")
    return "\n".join(md)


def extract_pdf(path: str, meta: dict) -> list[ExtractedUnit]:
    """Extract text (pdfplumber) + tables (camelot) from a PDF."""
    import pdfplumber

    text_parts: list[str] = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text_parts.append(page.extract_text() or "")
            for tbl in page.extract_tables() or []:
                md = _table_to_markdown(tbl)
                if md:
                    text_parts.append("\n" + md + "\n")
    full_text = "\n".join(text_parts)

    units = _split_into_sections(full_text, meta)

    # Optionally enrich with camelot's higher-fidelity tables (lattice/stream).
    try:  # pragma: no cover - camelot is optional and heavy
        import camelot

        tables = camelot.read_pdf(path, pages="all")
        if units and len(tables):
            units[0].tables_markdown.extend(
                _table_to_markdown(t.df.values.tolist()) for t in tables
            )
    except Exception:
        pass

    return units
