"""Vector / document store.

The default `InMemoryStore` loads a JSONL corpus and holds it in memory. It is
fully offline and is what dev mode uses. Production backends (Qdrant, pgvector)
implement the same tiny interface so the rest of the app doesn't change.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, Protocol

from .models import Chunk


class Store(Protocol):
    def all_chunks(self) -> list[Chunk]: ...
    def get(self, chunk_id: str) -> Chunk | None: ...


class InMemoryStore:
    """Loads chunks from a JSONL file into memory."""

    def __init__(self, chunks: Iterable[Chunk]):
        self._chunks: list[Chunk] = list(chunks)
        self._by_id: dict[str, Chunk] = {c.id: c for c in self._chunks}

    @classmethod
    def from_jsonl(cls, path: str | Path) -> "InMemoryStore":
        path = Path(path)
        chunks: list[Chunk] = []
        if not path.exists():
            raise FileNotFoundError(
                f"Corpus not found at {path}. Run the ingestion pipeline or point "
                f"CORPUS_PATH at a valid JSONL file."
            )
        with path.open("r", encoding="utf-8") as fh:
            for line_no, line in enumerate(fh, 1):
                line = line.strip()
                if not line or line.startswith("//"):
                    continue
                try:
                    chunks.append(Chunk.from_dict(json.loads(line)))
                except json.JSONDecodeError as exc:  # pragma: no cover
                    raise ValueError(f"Bad JSON on line {line_no} of {path}: {exc}") from exc
        if not chunks:
            raise ValueError(f"Corpus at {path} contained no chunks.")
        return cls(chunks)

    def all_chunks(self) -> list[Chunk]:
        return self._chunks

    def get(self, chunk_id: str) -> Chunk | None:
        return self._by_id.get(chunk_id)

    def __len__(self) -> int:
        return len(self._chunks)


def load_store(corpus_path: str | Path, backend: str = "inmemory") -> Store:
    """Factory. Only 'inmemory' works offline; others require their SDKs."""
    if backend == "inmemory":
        return InMemoryStore.from_jsonl(corpus_path)
    if backend == "qdrant":  # pragma: no cover - requires qdrant-client + network
        raise NotImplementedError(
            "Qdrant backend selected. Install qdrant-client and implement "
            "QdrantStore following the Store protocol. Dev/offline uses 'inmemory'."
        )
    if backend == "pgvector":  # pragma: no cover
        raise NotImplementedError(
            "pgvector backend selected. Install psycopg + pgvector and implement "
            "PgVectorStore following the Store protocol."
        )
    raise ValueError(f"Unknown vector backend: {backend}")
