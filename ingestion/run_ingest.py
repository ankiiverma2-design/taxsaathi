"""Ingestion orchestrator: fetch -> extract -> chunk -> embed/upsert.

Ties the four stages together into one runnable command. Requires network +
`httpx`, `pyyaml`, `beautifulsoup4` (and `pdfplumber` for PDF sources); run it in
your own environment. In the offline sandbox use the pre-built seed corpus.

Examples
--------
    # Build a JSONL corpus the backend can load in dev/inmemory mode:
    python run_ingest.py --backend jsonl --out seed/corpus.jsonl

    # Embed and upsert straight into Qdrant (reads QDRANT_* + EMBEDDING_* from .env):
    python run_ingest.py --backend qdrant
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from chunk import chunk_units
from extract import extract_html, extract_pdf
from fetch import RAW_DIR, fetch_all

HERE = Path(__file__).resolve().parent


def _load_sources() -> list[dict]:
    with (HERE / "sources.yaml").open() as fh:
        return yaml.safe_load(fh).get("sources", [])


def build_chunks(doc_version: str) -> list[dict]:
    sources = _load_sources()
    all_units = []
    for src in sources:
        raw_dir = RAW_DIR / src["id"]
        content = raw_dir / "content.bin"
        if not content.exists():
            print(f"[skip] no raw content for {src['id']} (run fetch first)")
            continue
        meta = {
            "id": src["id"], "name": src["name"], "doc_type": src["doc_type"],
            "jurisdiction": src.get("jurisdiction", "central"),
            "source_url": src["url"], "effective_date": src.get("effective_date", ""),
        }
        raw = content.read_bytes()
        if src["url"].lower().endswith(".pdf") or src["doc_type"] == "rate_schedule":
            units = extract_pdf(str(content), meta)
        else:
            units = extract_html(raw, meta)
        print(f"[ok]   {src['id']}: {len(units)} units")
        all_units.extend(units)

    chunks = chunk_units(all_units, doc_version=doc_version)
    print(f"\nProduced {len(chunks)} chunks from {len(all_units)} units")
    return chunks


def main() -> None:
    ap = argparse.ArgumentParser(description="Run the full ingestion pipeline.")
    ap.add_argument("--skip-fetch", action="store_true", help="use already-downloaded raw/")
    ap.add_argument("--backend", default="jsonl", choices=["jsonl", "qdrant"])
    ap.add_argument("--out", default="seed/corpus.jsonl")
    ap.add_argument("--version", default="v1", help="doc_version tag for this run")
    args = ap.parse_args()

    if not args.skip_fetch:
        fetch_all()

    chunks = build_chunks(doc_version=args.version)

    processed = HERE / "processed" / "chunks.jsonl"
    processed.parent.mkdir(parents=True, exist_ok=True)
    processed.write_text(
        "\n".join(json.dumps(c, ensure_ascii=False) for c in chunks), encoding="utf-8"
    )
    print(f"Wrote processed chunks -> {processed}")

    import embed_upsert
    if args.backend == "jsonl":
        embed_upsert.write_jsonl(chunks, args.out)
    else:  # pragma: no cover
        from app.config import settings  # type: ignore

        embed_upsert.upsert_qdrant(chunks, settings,
                                   settings.embedding_provider, settings.embedding_model)


if __name__ == "__main__":
    main()
