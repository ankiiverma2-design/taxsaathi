"""Stage 1 - FETCH: download official documents and cache them raw.

Reads sources.yaml, downloads each URL (HTML/PDF), and stores the raw bytes under
ingestion/raw/<source_id>/ along with a manifest recording source_url + fetch time
+ content hash. Idempotent: unchanged content (same hash) is skipped.

NOTE: requires network + `httpx` + `pyyaml`. In the offline sandbox this is a
scaffold; run it in your own environment. The pre-built seed corpus in
ingestion/seed/ lets you develop the whole app without running this.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parent / "raw"


def _hash(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def fetch_all(sources_yaml: str = "sources.yaml") -> None:
    import httpx  # local import so the module imports without the dep
    import yaml

    here = Path(__file__).resolve().parent
    with (here / sources_yaml).open() as fh:
        config = yaml.safe_load(fh)

    RAW_DIR.mkdir(exist_ok=True)
    manifest: list[dict] = []

    with httpx.Client(follow_redirects=True, timeout=60,
                      headers={"User-Agent": "TaxSaathi-ingest/0.1"}) as client:
        for src in config.get("sources", []):
            dest = RAW_DIR / src["id"]
            dest.mkdir(parents=True, exist_ok=True)
            try:
                resp = client.get(src["url"])
                resp.raise_for_status()
            except Exception as exc:  # pragma: no cover
                print(f"[warn] failed to fetch {src['id']}: {exc}", file=sys.stderr)
                continue
            content = resp.content
            digest = _hash(content)
            out = dest / "content.bin"
            if out.exists() and _hash(out.read_bytes()) == digest:
                print(f"[skip] {src['id']} unchanged")
            else:
                out.write_bytes(content)
                print(f"[ok]   {src['id']} ({len(content)} bytes)")
            manifest.append({
                "id": src["id"], "name": src["name"], "doc_type": src["doc_type"],
                "jurisdiction": src.get("jurisdiction", "central"),
                "source_url": src["url"], "hash": digest,
            })

    (RAW_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"\nFetched {len(manifest)} sources -> {RAW_DIR}")


if __name__ == "__main__":
    fetch_all()
