"""Stage 4 - EMBED + UPSERT: write chunks to the vector store.

For dev/offline, "upsert" simply writes a JSONL corpus that the InMemoryStore
loads. For production, point this at Qdrant/pgvector: embed each chunk and upsert
with its metadata payload, marking any superseded versions instead of deleting.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def write_jsonl(chunks: list[dict], out_path: str) -> None:
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for c in chunks:
            fh.write(json.dumps(c, ensure_ascii=False) + "\n")
    print(f"Wrote {len(chunks)} chunks -> {out}")


def upsert_qdrant(chunks: list[dict], settings) -> None:  # pragma: no cover
    from qdrant_client import QdrantClient
    from qdrant_client.http import models as qm  # noqa: F401

    _ = QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key)
    raise NotImplementedError(
        "Embed each chunk and upsert points (id, vector, payload=metadata) into the "
        "Qdrant collection. Mark superseded chunks via payload flag, do not delete."
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Write processed chunks to a corpus.")
    ap.add_argument("--in", dest="inp", required=True, help="processed chunks JSONL")
    ap.add_argument("--out", dest="out", default="seed/corpus.jsonl")
    args = ap.parse_args()
    with open(args.inp, encoding="utf-8") as fh:
        data = [json.loads(l) for l in fh if l.strip()]
    write_jsonl(data, args.out)
