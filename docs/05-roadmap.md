# 05 — Roadmap, Repo Structure & Definition of Done

## Proposed repo structure

This planning repo can grow into the full project. Suggested layout:

```
taxsaathi/
├── README.md
├── docs/
│   ├── 01-architecture.md
│   ├── 02-data-pipeline.md
│   ├── 03-rag-and-guardrails.md
│   ├── 04-tech-stack-and-frontend.md
│   └── 05-roadmap.md
│
├── backend/                      # FastAPI service
│   ├── app/
│   │   ├── main.py               # FastAPI app, /chat, /feedback, /health
│   │   ├── config.py             # env/settings
│   │   ├── rag/
│   │   │   ├── retrieve.py       # hybrid search (dense + BM25 + RRF)
│   │   │   ├── rerank.py         # cross-encoder rerank
│   │   │   ├── generate.py       # grounded generation + streaming
│   │   │   ├── prompts.py        # system/grounding prompts (multilingual)
│   │   │   └── guardrails.py     # input + output guardrails
│   │   ├── lang.py               # language detection + query expansion
│   │   └── telemetry.py          # logging / cost / eval hooks
│   ├── requirements.txt
│   └── .env.example
│
├── ingestion/                    # offline pipeline
│   ├── fetch.py                  # download from CBIC / income tax portals
│   ├── extract.py                # PDF/HTML → clean text (tables!)
│   ├── chunk.py                  # legal-unit-aware chunking
│   ├── embed_upsert.py           # embed + write to vector DB
│   ├── sources.yaml              # source registry (URLs, doc_type, cadence)
│   └── CHANGELOG.md              # corpus update history
│
├── eval/
│   ├── goldset.jsonl             # 50–100 QA pairs w/ expected sources
│   └── run_eval.py               # retrieval + groundedness + refusal metrics
│
└── frontend/                     # (built in Lovable; export/mirror here if desired)
```

> The **frontend lives in Lovable**; you can mirror its exported code here for version control,
> or keep Lovable as the source of truth and this repo for backend + ingestion + docs.

---

## Phase 0 — Planning & docs ✅ (this repo)
- [x] Architecture, data pipeline, RAG/guardrails, stack, roadmap documented.

## Phase 1 — MVP (target ~2–3 weeks)
**Goal: prove grounded, cited, Hindi+English GST answers on a small corpus.**
- [ ] Ingest ~50 core GST documents (see `02-data-pipeline.md` §6) with full metadata.
- [ ] Hybrid retrieval + reranking working.
- [ ] Grounded generation with citations, in Hindi + English.
- [ ] Input + output guardrails; "I don't know" fallback.
- [ ] `POST /chat` streaming endpoint + `/feedback` + `/health`.
- [ ] Lovable chat UI: streaming answers, citation cards, language switch, disclaimer.
- [ ] `eval/goldset.jsonl` with ≥30 questions (incl. unanswerable ones) + passing metrics.

**MVP done when:** a Hindi query about a covered GST topic returns a correct, cited answer, and
an out-of-corpus query correctly refuses instead of hallucinating — verified on the goldset.

## Phase 2 — Depth & languages (~3–4 weeks)
- [ ] Add Income Tax Act + CBDT circulars + Finance Act handling.
- [ ] Add Tamil + Telugu (and 1–2 more) with native-speaker QA.
- [ ] Conversation memory (multi-turn follow-ups).
- [ ] Effective-date / historical-period queries ("rule in FY 2023-24").
- [ ] Expand goldset to 100+, add multilingual eval.

## Phase 3 — Product & trust (ongoing)
- [ ] Freshness automation: scheduled re-ingest + Budget/GST-Council triggers + CHANGELOG.
- [ ] User accounts + "business profile" for personalized answers (turnover, state, scheme).
- [ ] Feedback loop → weekly review of 👎 answers → fix corpus/prompts.
- [ ] Cost/latency dashboards; caching layer for common questions.
- [ ] (Optional) "Escalate to a real CA" handoff — a monetization path.

---

## Definition of "bulletproof" (acceptance checklist)

An answer is acceptable only if **all** hold:
- [ ] Backed by retrieved legal text (grounded) — no outside-knowledge claims.
- [ ] Every factual claim, rate, date, and threshold is cited to a real source.
- [ ] Correctly refuses when the corpus lacks the answer.
- [ ] Answers in the user's language with English citations preserved.
- [ ] Carries the disclaimer.
- [ ] Passes the eval goldset with no metric regressions.

---

## Immediate next steps for you
1. **Attach your repo** — I'll scaffold `backend/`, `ingestion/`, and `eval/` to match this plan.
2. **Pick the DB path** — Qdrant (best hybrid search) vs Supabase/pgvector (one-DB simplicity).
3. **Pick LLM(s) to test** — I'd start GPT-4o or Claude, and benchmark Sarvam for Hindi/regional.
4. **Confirm MVP corpus** — GST-only, ~50 docs, Hindi+English (recommended) or adjust.
5. Then build the frontend in Lovable against the `/chat` contract in `04-tech-stack-and-frontend.md`.
