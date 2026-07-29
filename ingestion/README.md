# Ingestion pipeline

Builds and refreshes the tax-law knowledge base. Stages:

```
fetch.py   → download official docs (sources.yaml) into raw/  [needs network + httpx]
extract.py → HTML/PDF → structured ExtractedUnits (tables!)   [needs bs4/pdfplumber]
chunk.py   → ExtractedUnits → legal-unit chunks + metadata     [stdlib]
embed_upsert.py → write JSONL corpus, or upsert to Qdrant/pgvector
```

## Dev / offline

You do **not** need to run the pipeline to develop the app. A ready-made seed corpus
lives at `seed/gst_seed.jsonl` and is what the backend loads by default
(`CORPUS_PATH`). It contains hand-written, cited summaries of common GST / income-tax
provisions, marked `"seed": true`.

## Production run (in your own environment, with network)

```bash
pip install httpx pyyaml beautifulsoup4 pdfplumber camelot-py
python fetch.py                       # → raw/
# implement extract_html/extract_pdf for your target portal layouts
python -c "..."                       # extract → chunk → processed/chunks.jsonl
python embed_upsert.py --in processed/chunks.jsonl --out seed/corpus.jsonl
```

## Rules

- Official/primary sources only in the authoritative corpus.
- Respect robots.txt + terms of use; rate-limit; cache raw downloads.
- Every chunk carries `effective_date` + `source_url`.
- Never delete superseded law — mark `superseded: true` and set `superseded_by`.
- Log every corpus change in `CHANGELOG.md`.
