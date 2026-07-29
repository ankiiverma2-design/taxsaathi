# 02 — Data Pipeline (the real moat)

> **60% of your effort goes here.** Anyone can call an LLM. Almost no one has a clean, current,
> well-chunked, correctly-cited Indian tax corpus. Garbage in → confidently wrong bot.

---

## 1. Sources (official first, always)

Prefer **primary/official** sources. Never scrape random blogs into the authoritative corpus
(you can use them for FAQ phrasing, not as legal ground truth).

### GST
- **CBIC-GST portal** — CGST Act, IGST Act, UTGST Act, Compensation Cess Act, Rules.
- **GST notifications, circulars, orders** (central + state).
- **GST rate finder / HSN–SAC schedules**.
- **GST Council meeting decisions** (for context on upcoming changes).

### Income Tax
- **Income Tax Department portal (incometax.gov.in)** — Income Tax Act 1961, Rules 1962.
- **CBDT circulars & notifications**.
- **Finance Acts** (annual Budget changes) — critical for `effective_date` handling.
- **Forms & instructions** (ITR forms, TDS forms, etc.).

### Supporting (secondary — label clearly, lower trust weight)
- Official FAQs published by CBIC / Income Tax Dept.
- Curated plain-language explanations you write/verify yourself.

> ⚖️ **Compliance note:** Government legal texts are generally public, but always check each
> portal's terms of use, respect `robots.txt`, rate-limit your scraper, and cache raw files.
> Attribute sources. Do not redistribute copyrighted commentary from private publishers.

---

## 2. Ingestion pipeline stages

```
[1] FETCH        → download PDFs/HTML, store raw + record source_url + fetch_date
[2] EXTRACT      → PDF/HTML → clean text (handle tables, footnotes, section numbering)
[3] NORMALIZE    → strip boilerplate, fix unicode, detect language, tag structure
[4] SEGMENT      → split into legal units (Section / Rule / clause / notification)
[5] CHUNK        → size-bound chunks that respect legal boundaries (see §4)
[6] ENRICH       → attach metadata (law, section, effective_date, superseded, ...)
[7] EMBED        → dense vectors (bge-m3) + build sparse/BM25 index
[8] UPSERT       → write to vector DB; mark superseded versions
[9] VERIFY       → spot-check citations resolve to correct source_url + text
```

Make each stage **idempotent** and **content-hashed** so re-runs only touch changed documents.

---

## 3. Extraction gotchas (Indian tax docs are messy)

- **PDFs with tables** (rate schedules, TDS rates): use a table-aware extractor
  (`pdfplumber`, `camelot`, or `unstructured`). Keep tables as markdown so the LLM reads them.
- **Amendment language:** "In section 16, in sub-section (2), after clause (b)…". Preserve the
  parent context or the chunk becomes meaningless.
- **Numbering schemes:** Sections, sub-sections (1)(2), clauses (a)(b), provisos, explanations.
  Capture these as structured metadata — users literally search "Section 16(2)(c)".
- **Bilingual PDFs:** some notifications are Hindi + English. Split and tag `language`.

---

## 4. Chunking strategy (do NOT naively split by 500 chars)

Legal text is hierarchical. Chunk to **respect legal units**:

- **One chunk ≈ one section / rule / clause**, up to a max token budget (~500–800 tokens).
- If a section is too long, split by sub-section but **prepend the section heading + a short
  parent summary** to every child chunk so it stays self-contained.
- For **notifications/circulars**: chunk by the notification (they're usually short); keep the
  notification number + date in the text *and* metadata.
- For **rate schedules/tables**: one chunk per logical table block; keep column headers with
  every row group.
- Add a small **"breadcrumb" header** to each chunk, e.g.
  `CGST Act 2017 > Chapter V > Section 16 > (2)(c)` — hugely improves retrieval + citation.

---

## 5. Freshness & versioning (this makes it bulletproof over time)

Tax law changes constantly. The pipeline must handle this explicitly:

- Every chunk has `effective_date` and (optionally) `sunset_date`.
- When a provision is amended/superseded, **don't delete the old one** — mark
  `superseded = true` and set `superseded_by`. This lets the bot answer "what was the rule in
  FY 2023-24?" correctly.
- Retrieval **defaults to current law** (`effective_date <= today AND superseded = false`) but
  can be widened when the user asks about a past period.
- Schedule re-ingestion (e.g. weekly) + a manual trigger for Budget day / big GST Council
  decisions.
- Keep a `CHANGELOG` of corpus updates so you can trace answer changes to data changes.

---

## 6. Minimal MVP corpus (start small, prove it works)

Don't ingest all of Indian tax law on day one. Start with **~50 high-value GST documents**:
- CGST Act — the ~30 most-asked sections (registration, ITC, invoicing, returns, composition
  scheme, e-way bills, penalties).
- Core GST notifications on rates + thresholds.
- GST rate schedule (common HSN/SAC).
- Official GST FAQs.

Prove grounding + citations + Hindi answers work on this, *then* scale the corpus.

---

## 7. Quality gates before a chunk goes "live"

- Citation resolves: `section`/`notification_no` + `source_url` actually point to the text.
- No empty/garbled chunks (min length, unicode sanity check).
- `effective_date` present for every legal-text chunk.
- Duplicate detection via content hash.
- Random 5% manual review each ingest run.
