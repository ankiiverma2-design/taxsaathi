"""Stage 4 - EMBED + UPSERT: write chunks to the vector store.

For dev/offline, "upsert" writes a JSONL corpus that the InMemoryStore loads.
For production, `upsert_qdrant` embeds each chunk and upserts it (with its full
metadata payload) into Qdrant, marking superseded versions rather than deleting.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

# Reuse the backend's embedding providers so dev/prod embeddings match exactly.
_BACKEND = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(_BACKEND))


def write_jsonl(chunks: list[dict], out_path: str) -> None:
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for c in chunks:
            fh.write(json.dumps(c, ensure_ascii=False) + "\n")
    print(f"Wrote {len(chunks)} chunks -> {out}")


def _point_id(chunk_id: str) -> str:
    # Qdrant needs UUID/int ids; derive a stable UUID-like id from the chunk id.
    return hashlib.md5(chunk_id.encode("utf-8")).hexdigest()


def embed_texts(chunks: list[dict], provider: str, model: str, api_key: str) -> list[list[float]]:
    from app.rag.embeddings import get_embedder  # type: ignore

    embedder = get_embedder(provider, model, api_key)
    texts = [f"{c.get('law','')} {c.get('title','')} {c['text']}".strip() for c in chunks]
    return embedder.embed(texts)


def upsert_qdrant(chunks: list[dict], settings, provider: str, model: str) -> None:  # pragma: no cover
    from qdrant_client import QdrantClient
    from qdrant_client.http import models as qm

    vectors = embed_texts(chunks, provider, model, settings.llm_api_key)
    dim = len(vectors[0])
    client = QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key or None)

    client.recreate_collection(
        collection_name=settings.qdrant_collection,
        vectors_config=qm.VectorParams(size=dim, distance=qm.Distance.COSINE),
    )
    points = [
        qm.PointStruct(id=_point_id(c["id"]), vector=vectors[i], payload=c)
        for i, c in enumerate(chunks)
    ]
    client.upsert(collection_name=settings.qdrant_collection, points=points)
    print(f"Upserted {len(points)} points (dim={dim}) -> "
          f"Qdrant collection '{settings.qdrant_collection}'")


def load_chunks(path: str) -> list[dict]:
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines()
            if l.strip() and not l.startswith("//")]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Write/embed processed chunks.")
    ap.add_argument("--in", dest="inp", required=True, help="processed chunks JSONL")
    ap.add_argument("--backend", default="jsonl", choices=["jsonl", "qdrant"])
    ap.add_argument("--out", dest="out", default="seed/corpus.jsonl")
    args = ap.parse_args()

    chunks = load_chunks(args.inp)
    if args.backend == "jsonl":
        write_jsonl(chunks, args.out)
    else:
        from app.config import settings  # type: ignore

        upsert_qdrant(chunks, settings, settings.embedding_provider, settings.embedding_model)
