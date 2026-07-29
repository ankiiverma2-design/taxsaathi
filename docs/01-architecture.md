# 01 — Architecture

## System overview

TaxSaathi is a classic **RAG** system with strong guardrails tuned for a high-stakes legal
domain. There are three moving parts:

1. **Ingestion pipeline** (offline/scheduled) — builds and refreshes the tax-law knowledge base.
2. **Retrieval + generation API** (online) — answers user questions, grounded and cited.
3. **Frontend** (Lovable) — the chat experience.

```
┌──────────────────────────────────────────────────────────────────────┐
│  FRONTEND — Lovable (React + Tailwind)                                 │
│  • Chat UI with streaming answers                                      │
│  • Language switcher (Hindi / English / Tamil / Telugu / ...)          │
│  • Citation cards (expandable: shows Act, section, source URL, date)   │
│  • Persistent disclaimer banner                                        │
└───────────────────────────────┬──────────────────────────────────────┘
                                │  HTTPS  (POST /chat, SSE stream)
┌───────────────────────────────▼──────────────────────────────────────┐
│  BACKEND API — FastAPI (Python)                                        │
│                                                                        │
│   Request flow (see below):                                            │
│   1. Language detect → 2. Input guardrail → 3. Retrieve →              │
│   4. Rerank → 5. Generate (grounded + cited) → 6. Output guardrail     │
│                                                                        │
│   Also: rate limiting, logging, feedback capture, eval hooks           │
└──────────┬──────────────────────────────────────┬─────────────────────┘
           │                                      │
┌──────────▼───────────────┐        ┌─────────────▼──────────────────────┐
│  VECTOR DB               │        │  LLM PROVIDER                       │
│  Qdrant / pgvector       │        │  GPT-4o / Claude / Sarvam / Krutrim │
│  • dense vectors         │        │  • generation only                  │
│  • sparse (BM25) index   │        │  • strict grounding prompt          │
│  • rich metadata         │        └─────────────────────────────────────┘
└──────────▲───────────────┘
           │ upsert
┌──────────┴───────────────────────────────────────────────────────────┐
│  INGESTION PIPELINE (scheduled: e.g. weekly + on-demand)               │
│  scrape → clean → chunk → embed → upsert (with effective_date,         │
│  source_url, doc_type, doc_version, jurisdiction)                      │
└────────────────────────────────────────────────────────────────────────┘
```

---

## The 6-step request flow (this is the product)

### Step 1 — Language detection
Detect the query language (fastText / `langdetect` / LLM). Store it. We answer in this language
but retrieve against English law (the authoritative text). For non-English queries we also
create an English "search version" of the query to improve retrieval.

### Step 2 — Input guardrail
A cheap classifier (small LLM call or rules) checks:
- Is this a tax/accounting question? (reject off-topic: "write me a poem")
- Is it safe? (reject attempts to get help evading tax illegally vs. legitimate planning)
- Is it a greeting/meta question? (handle without retrieval)

### Step 3 — Retrieve (hybrid search)
Run **both**:
- **Dense** (semantic) search over embeddings — catches paraphrased/conceptual questions.
- **Sparse** (BM25 / keyword) search — critical for exact identifiers like `Section 44AD`,
  `GSTR-3B`, `Notification 12/2017`, HSN codes.

Merge results (Reciprocal Rank Fusion). Filter by metadata when possible (e.g. only
`effective_date <= today` and `superseded = false`). Return top ~20 candidates.

### Step 4 — Rerank
A cross-encoder reranker (`bge-reranker-v2-m3` or Cohere Rerank) scores the 20 candidates
against the query and keeps the **best 5–6**. This step dramatically improves precision and is
the cheapest big accuracy win.

### Step 5 — Generate (grounded + cited)
Send the reranked chunks + the question to the LLM with a strict system prompt:
- "Answer **only** from the provided context."
- "Cite each claim as `[Source N]`."
- "If the context is insufficient, say so — do not use outside knowledge."
- "Answer in `{user_language}`; keep legal terms + citations in English."
Stream the answer back.

### Step 6 — Output guardrail
Before/while returning:
- Verify the answer's claims map to retrieved chunks (self-check LLM call or citation coverage
  check). If coverage is low → downgrade to "I couldn't find this clearly in the law…"
- Attach the citation cards (mapping `[Source N]` → real metadata).
- Append the standard disclaimer.

---

## Data model (chunk metadata)

Every chunk stored in the vector DB carries:

```json
{
  "id": "cgst-act-2017-s16-c2",
  "text": "…the actual legal text of the chunk…",
  "doc_type": "act | rule | notification | circular | faq | rate_schedule",
  "law": "CGST Act 2017",
  "section": "16",
  "clause": "2",
  "title": "Eligibility and conditions for taking input tax credit",
  "source_url": "https://cbic-gst.gov.in/...",
  "jurisdiction": "central | state:MH | ...",
  "effective_date": "2017-07-01",
  "superseded": false,
  "superseded_by": null,
  "language": "en",
  "doc_version": "2024-04-01-ingest",
  "hash": "sha256:…"
}
```

This metadata powers freshness, filtering, and accurate citations — it's not optional.

---

## Non-functional requirements

- **Latency:** target < 4s to first token (streaming hides the rest).
- **Cost per query:** track it; target < ₹2–4/query at MVP (embeddings cached, small rerank,
  one generation call).
- **Observability:** log query, retrieved chunk IDs, model, latency, cost, and user feedback for
  every request. This is your eval goldmine.
- **Privacy:** don't store PII beyond what's needed; let users chat without an account at MVP.
