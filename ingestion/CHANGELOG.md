# Corpus Changelog

Track every change to the knowledge base so answer changes can be traced to data
changes. Prepend new entries.

## 2024-xx-xx — Seed (v0)
- Added 16-chunk hand-written **seed** corpus (`seed/gst_seed.jsonl`) covering common
  GST topics (registration threshold, composition scheme, ITC, blocked credits,
  invoicing, returns, e-way bill, reverse charge, HSN, interest) plus Income-tax
  s44AD and s80C.
- These are **summaries with citations**, marked `"seed": true`, for development/demo.
- **TODO:** replace with verbatim, dated, verified provisions from the ingestion
  pipeline before any production use.
