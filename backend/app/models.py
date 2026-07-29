"""Data models shared across the app.

These are plain dataclasses (stdlib only) so the core RAG library stays
importable without FastAPI/pydantic. The API layer maps these to/from
pydantic request/response models in `main.py`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Chunk:
    """A single retrievable unit of tax law with full citation metadata."""

    id: str
    text: str
    law: str = ""
    section: str = ""
    clause: str = ""
    title: str = ""
    doc_type: str = "act"  # act | rule | notification | circular | faq | rate_schedule
    source_url: str = ""
    jurisdiction: str = "central"
    effective_date: str = ""
    superseded: bool = False
    superseded_by: str | None = None
    language: str = "en"
    doc_version: str = ""
    tags: list[str] = field(default_factory=list)
    seed: bool = False

    def breadcrumb(self) -> str:
        parts = [p for p in [self.law, f"Section {self.section}" if self.section else "",
                             f"({self.clause})" if self.clause else ""] if p]
        return " > ".join(parts) if parts else self.title

    def citation_label(self) -> str:
        if self.doc_type == "notification" and self.section:
            return f"{self.law}, Notification {self.section}".strip(", ")
        bits = [self.law]
        if self.section:
            sec = f"Section {self.section}"
            if self.clause:
                sec += f"({self.clause})"
            bits.append(sec)
        return ", ".join([b for b in bits if b]) or self.title

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Chunk":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in d.items() if k in known})


@dataclass
class Scored:
    """A chunk paired with a retrieval/rerank score."""

    chunk: Chunk
    score: float
    dense_rank: int | None = None
    sparse_rank: int | None = None


@dataclass
class Source:
    """A citation surfaced to the frontend."""

    n: int
    law: str
    section: str
    title: str
    snippet: str
    source_url: str
    effective_date: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "n": self.n,
            "law": self.law,
            "section": self.section,
            "title": self.title,
            "snippet": self.snippet,
            "source_url": self.source_url,
            "effective_date": self.effective_date,
        }


@dataclass
class Answer:
    """The full result of a chat turn."""

    text: str
    sources: list[Source]
    grounded: bool
    confidence: str  # high | medium | low | none
    language: str
    refused: bool = False
