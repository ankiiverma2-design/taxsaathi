# Handoff — continuing TaxSaathi on another platform

This project was scaffolded in a browser-based sandbox. Everything lives in this
GitHub repo, so you can continue anywhere (your laptop, another IDE, a cloud VM).
This guide is the single place that tells you **where things stand** and **exactly
what to do next**.

> **Good news for a normal machine:** the sandbox had no internet, so some steps used
> workarounds. On your own platform, `pip install`, `git push`, `docker`, and the
> `gh` CLI all work normally — ignore any sandbox-specific notes below.

---

## 1. Current status

**Repo:** `github.com/ankiiverma2-design/taxsaathi`

**Branches / PRs open at handoff:**
| PR | Branch | Contents | Merge? |
|----|--------|----------|--------|
| #1 | `feature/production-grade` | Qdrant/pgvector stores, OpenAI/Anthropic/Cohere/bge providers, output guardrails, ingestion parsers, pytest suite, GitHub Actions CI, Docker | ✅ |
| #2 | `add-render-blueprint` | `render.yaml` (Render deploy) | ✅ |
| #3 | `docs/contributing-deploy-license-api` | CONTRIBUTING, DEPLOY, LICENSE, docs/API.md, this HANDOFF | ✅ |

**What already works (verified offline):** grounded + cited RAG in dev mode,
multilingual (Hindi/Hinglish/English), refusal on out-of-corpus questions, streaming
API, 23 passing unit tests, eval at 100% retrieval / 1.00 citation recall / 6/6 refusal.

**What is NOT done yet:** the corpus is a small hand-written **seed** (marked
`"seed": true`); real production providers are implemented but never run live; no
frontend built yet.

---

## 2. Remaining steps (in order)

### Step 0 — Consolidate to `main`
Merge the open PRs so `main` has everything. Suggested order: **#2 → #3 → #1**
(they touch different files and won't conflict).

### Step 1 — Get the code on your platform
```bash
git clone https://github.com/ankiiverma2-design/taxsaathi.git
cd taxsaathi
```

### Step 2 — Run it locally (dev mode, no keys)
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
# open ../frontend/demo.html and ask a question
```

### Step 3 — Run tests + evaluation
```bash
cd backend && python -m pytest        # 23 tests
cd .. && python eval/run_eval.py       # quality gate
```

### Step 4 — Replace the seed corpus with real law  ⭐ *the critical path / the moat*
This is the highest-value remaining work. The bot is only as good as its corpus.
1. Implement/verify the fetchers for your target sources in `ingestion/sources.yaml`.
2. Tune `ingestion/extract.py` (`extract_html` / `extract_pdf`) to the exact page/PDF
   layouts of CBIC / Income-Tax portals (section splitting, tables).
3. Run the pipeline:
   ```bash
   cd ingestion
   pip install httpx pyyaml beautifulsoup4 pdfplumber camelot-py
   python run_ingest.py --backend jsonl --out seed/corpus.jsonl   # for dev/inmemory
   ```
4. Point `CORPUS_PATH` at the new corpus (or upsert to Qdrant — Step 5).
5. Log the change in `ingestion/CHANGELOG.md`. Keep `effective_date` + `source_url`
   on every chunk; mark superseded law instead of deleting.

### Step 5 — Provision production services
Pick providers and set them in `.env` (or the host's env). See `backend/.env.example`.
- **LLM:** OpenAI (`gpt-4o`) or Anthropic — and benchmark **Sarvam/Krutrim** for
  Hindi/regional quality on your goldset.
- **Embeddings:** `EMBEDDING_PROVIDER=local` with `BAAI/bge-m3` (multilingual, self-host)
  or `openai`.
- **Vector DB:** stand up **Qdrant** (Qdrant Cloud or `docker compose up qdrant`), set
  `VECTOR_BACKEND=qdrant` + `QDRANT_URL`/`QDRANT_API_KEY`, then populate it:
  ```bash
  cd ingestion && python run_ingest.py --backend qdrant
  ```
- **Reranker:** `RERANKER_PROVIDER=local` (bge-reranker-v2-m3) or `cohere`.
- Set `APP_MODE=prod`. Optionally `SELF_CHECK=true` for the extra grounding LLM call.
- Uncomment the matching optional deps in `backend/requirements.txt`.

### Step 6 — Deploy the backend
- **Render:** merge `render.yaml` to `main`, create a Blueprint, set env vars in the
  dashboard. Full walkthrough in [`DEPLOY.md`](DEPLOY.md).
- **Anywhere else:** `docker compose up --build` (backend + Qdrant), or ship the
  `Dockerfile` to Railway/Fly.io/a VM.

### Step 7 — Build the frontend in Lovable
Point Lovable at the deployed backend URL and follow [`frontend/README.md`](frontend/README.md)
+ the endpoint contract in [`docs/API.md`](docs/API.md). Must-haves: streaming answers,
**citation cards**, language switcher, disclaimer, feedback buttons, refused-state styling.
A working SSE parser to adapt is in `frontend/demo.html`.

### Step 8 — Close the loop
- Grow `eval/goldset.jsonl` to 100+ real questions (incl. unanswerable ones).
- Mine `backend/logs/` (👎 feedback via `/feedback`) weekly to find corpus gaps.
- Keep CI green — no metric regressions ship.

---

## 3. Longer-term roadmap (see `docs/05-roadmap.md`)
- **Phase 2:** Income Tax breadth, more languages (Tamil/Telugu) with native QA,
  conversation memory, historical-period queries ("rule in FY 2023-24").
- **Phase 3:** freshness automation (scheduled re-ingest + Budget/GST-Council triggers),
  user accounts + business profiles for personalized answers, cost/latency dashboards,
  optional "escalate to a real CA" handoff (a monetization path).

---

## 4. Where to look
```
README.md                 overview + quickstart
docs/01-architecture.md   system design + the 6-step request flow
docs/02-data-pipeline.md  sources, chunking, freshness (read before Step 4)
docs/03-rag-and-guardrails.md  retrieval, reranking, anti-hallucination, eval
docs/04-tech-stack-and-frontend.md  stack + Lovable contract
docs/05-roadmap.md        phases + definition of done
docs/API.md               endpoint reference
CONTRIBUTING.md           dev setup, tests, conventions
DEPLOY.md                 Render + Lovable walkthrough
backend/app/pipeline.py   the request flow, assembled
backend/app/rag/          retrieve · rerank · prompts · generate · guardrails
ingestion/                fetch → extract → chunk → embed/upsert (+ seed corpus)
eval/                     goldset + run_eval.py
```

---

## 5. Sandbox-specific notes (safe to ignore on a normal machine)
- The sandbox had **no internet**, so dependencies weren't installed there; `pytest`
  ran via a pre-provisioned interpreter. On your machine, `pip install -r
  backend/requirements.txt` just works.
- Pushes used a managed GitHub gateway. On your machine, use normal `git push` / the
  `gh` CLI with your own credentials.
- Production providers (Qdrant/OpenAI/Cohere/bge) are implemented but were never
  executed live (no network). Step 5 is their first real run — test on your goldset.
