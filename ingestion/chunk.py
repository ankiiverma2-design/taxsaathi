"""Stage 3 - CHUNK: turn ExtractedUnits into retrieval chunks with metadata.

Chunking respects legal boundaries (one chunk ~= one section/clause/notification)
and keeps chunks self-contained by prepending a breadcrumb + section title to any
sub-chunk. Chunks are size-bounded (~500-800 tokens) so long sections are split
without losing their parent context.
"""
from __future__ import annotations

import hashlib
import re

from extract import ExtractedUnit

MAX_TOKENS = 700          # soft cap per chunk
_WORD = re.compile(r"\S+")


def _approx_tokens(text: str) -> int:
    # rough heuristic: ~1.3 tokens per whitespace word
    return int(len(_WORD.findall(text)) * 1.3)


def _split_paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def _chunk_id(unit: ExtractedUnit, idx: int) -> str:
    base = f"{unit.source_id}-s{unit.section or '0'}-{unit.clause or ''}-{idx}"
    base = re.sub(r"[^a-zA-Z0-9\-]+", "-", base).strip("-")
    return base or "chunk-" + hashlib.md5(unit.text.encode()).hexdigest()[:10]


def chunk_units(units: list[ExtractedUnit], doc_version: str) -> list[dict]:
    """Produce a list of chunk dicts ready to embed + upsert."""
    chunks: list[dict] = []
    for unit in units:
        breadcrumb_bits = [b for b in [unit.law,
                                       f"Section {unit.section}" if unit.section else "",
                                       unit.title] if b]
        breadcrumb = " > ".join(breadcrumb_bits)

        # Merge any extracted tables into the body as markdown.
        body = unit.text
        if unit.tables_markdown:
            body += "\n\n" + "\n\n".join(unit.tables_markdown)

        if _approx_tokens(body) <= MAX_TOKENS:
            pieces = [body]
        else:
            pieces, buf = [], ""
            for para in _split_paragraphs(body):
                if _approx_tokens(buf + "\n\n" + para) > MAX_TOKENS and buf:
                    pieces.append(buf)
                    buf = para
                else:
                    buf = (buf + "\n\n" + para).strip()
            if buf:
                pieces.append(buf)

        for idx, piece in enumerate(pieces):
            # Prepend breadcrumb to sub-chunks so they stay self-contained.
            text = piece if len(pieces) == 1 else f"[{breadcrumb}] {piece}"
            chunks.append({
                "id": _chunk_id(unit, idx),
                "text": text,
                "law": unit.law,
                "section": unit.section,
                "clause": unit.clause,
                "title": unit.title,
                "doc_type": unit.doc_type,
                "source_url": unit.source_url,
                "jurisdiction": unit.jurisdiction,
                "effective_date": unit.effective_date,
                "superseded": False,
                "language": unit.language,
                "doc_version": doc_version,
                "hash": "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest(),
            })
    return chunks
