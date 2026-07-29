"""Vector / document store.

The default `InMemoryStore` loads a JSONL corpus and holds it in memory. It is
fully offline and is what dev mode uses.

Production backends (`QdrantStore`, `PgVectorStore`) implement the same tiny
interface plus an optional `doc_vectors()` so the existing HybridRetriever works
unchanged: on startup we pull the chunks (and their stored vectors) from the DB,
build the in-memory BM25 index, and reuse the DB's dense vectors for the dense
leg of hybrid search. For a legal corpus of up to ~100k chunks this is simple and
fast; beyond that, switch the dense leg to server-side ANN (see NOTE in QdrantStore).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, Protocol, runtime_checkable

from .models import Chunk


@runtime_checkable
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


class QdrantStore:  # pragma: no cover - requires qdrant-client + a running Qdrant
    """Reads all chunks + their stored dense vectors from a Qdrant collection.

    NOTE (scale-up): this loads the corpus into memory so the pure-python hybrid
    retriever can be reused verbatim. For very large corpora, keep only BM25 in
    memory and replace the dense leg with `client.query_points(...)` server-side
    ANN, fusing the returned dense hits with local BM25 ranks via RRF.
    """

    def __init__(self, url: str, api_key: str, collection: str):
        from qdrant_client import QdrantClient

        self.client = QdrantClient(url=url, api_key=api_key or None)
        self.collection = collection
        self._chunks: list[Chunk] = []
        self._vectors: list[list[float]] = []
        self._by_id: dict[str, Chunk] = {}
        self._load()

    def _load(self) -> None:
        offset = None
        while True:
            points, offset = self.client.scroll(
                collection_name=self.collection,
                with_payload=True,
                with_vectors=True,
                limit=256,
                offset=offset,
            )
            for p in points:
                payload = dict(p.payload or {})
                # The chunk text/metadata live in the payload; id mirrors chunk id.
                payload.setdefault("id", str(p.id))
                chunk = Chunk.from_dict(payload)
                self._chunks.append(chunk)
                self._by_id[chunk.id] = chunk
                vec = p.vector
                if isinstance(vec, dict):  # named vectors -> take the default
                    vec = next(iter(vec.values()))
                self._vectors.append(list(vec) if vec is not None else [])
            if offset is None:
                break
        if not self._chunks:
            raise ValueError(
                f"Qdrant collection '{self.collection}' is empty. Run ingestion "
                f"(embed_upsert.py) to populate it."
            )

    def all_chunks(self) -> list[Chunk]:
        return self._chunks

    def doc_vectors(self) -> list[list[float]]:
        return self._vectors

    def get(self, chunk_id: str) -> Chunk | None:
        return self._by_id.get(chunk_id)


class PgVectorStore:  # pragma: no cover - requires psycopg + pgvector
    """Reads chunks + vectors from a Postgres/pgvector table `taxsaathi_chunks`."""

    def __init__(self, dsn: str, table: str = "taxsaathi_chunks"):
        import psycopg

        self.conn = psycopg.connect(dsn)
        self.table = table
        self._chunks: list[Chunk] = []
        self._vectors: list[list[float]] = []
        self._by_id: dict[str, Chunk] = {}
        self._load()

    def _load(self) -> None:
        with self.conn.cursor() as cur:
            cur.execute(f"SELECT payload, embedding FROM {self.table}")
            for payload, embedding in cur.fetchall():
                data = payload if isinstance(payload, dict) else json.loads(payload)
                chunk = Chunk.from_dict(data)
                self._chunks.append(chunk)
                self._by_id[chunk.id] = chunk
                self._vectors.append(list(embedding) if embedding is not None else [])
        if not self._chunks:
            raise ValueError(f"Table {self.table} is empty. Run ingestion first.")

    def all_chunks(self) -> list[Chunk]:
        return self._chunks

    def doc_vectors(self) -> list[list[float]]:
        return self._vectors

    def get(self, chunk_id: str) -> Chunk | None:
        return self._by_id.get(chunk_id)


def load_store(corpus_path, backend: str = "inmemory", settings=None) -> Store:
    """Factory. 'inmemory' works offline; 'qdrant'/'pgvector' need their SDKs + a DB."""
    if backend == "inmemory":
        return InMemoryStore.from_jsonl(corpus_path)
    if backend == "qdrant":
        if settings is None:
            raise ValueError("Qdrant backend requires settings for URL/collection.")
        return QdrantStore(settings.qdrant_url, settings.qdrant_api_key,
                           settings.qdrant_collection)
    if backend == "pgvector":
        if settings is None:
            raise ValueError("pgvector backend requires settings for the DSN.")
        return PgVectorStore(settings.pg_dsn)
    raise ValueError(f"Unknown vector backend: {backend}")
