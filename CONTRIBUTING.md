# Contributing to TaxSaathi

Thanks for helping build a trustworthy tax assistant! This guide covers local dev
setup, running tests, and the conventions we follow.

## Ground rules

TaxSaathi answers high-stakes legal questions, so two rules are non-negotiable:

1. **Never let the bot answer from outside the retrieved context.** Any change to
   retrieval, prompting, or generation must keep answers grounded + cited.
2. **Every change is gated by the eval harness.** No metric regressions ship (see
   [Running the evaluation](#running-the-evaluation)).

## Prerequisites

- **Python 3.11+**
- (Optional, for production work) a Qdrant instance, and API keys for your chosen
  LLM / embedding / reranker providers.

## Local setup

```bash
git clone https://github.com/ankiiverma2-design/taxsaathi.git
cd taxsaathi/backend

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env                # defaults are dev mode — no API keys needed
```

## Running the app

```bash
# from backend/
uvicorn app.main:app --reload       # http://localhost:8000
```

Then open `frontend/demo.html` in a browser (set Backend URL to
`http://localhost:8000`), or curl it:

```bash
curl -N -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"What is the GST registration threshold?","language":"en"}'
```

Full stack (backend + Qdrant) via Docker:

```bash
docker compose up --build
```

## Running tests

```bash
# from backend/
python -m pytest                    # 23 unit tests: retrieval, grounding, guardrails, lang, pipeline
```

## Running the evaluation

The eval harness is the quality gate. Run it from the repo root:

```bash
python eval/run_eval.py
```

It reports **retrieval hit rate**, **citation recall**, and **refusal accuracy**, and
exits non-zero on any hard failure (CI enforces this). Current baseline: 100%
retrieval, 1.00 citation recall, 6/6 refusal.

When you change prompts, chunking, retrieval, or the corpus, **add or update cases**
in `eval/goldset.jsonl` — especially deliberately-unanswerable questions to keep
refusal behaviour honest.

## Project layout

```
backend/app/        FastAPI app + RAG pipeline (see backend/README.md)
  rag/              retrieve · rerank · prompts · generate · guardrails · embeddings
ingestion/          fetch → extract → chunk → embed/upsert  (+ seed corpus)
eval/               goldset.jsonl + run_eval.py
frontend/           demo.html test client + Lovable integration guide
docs/               architecture, data pipeline, RAG, stack, roadmap, API
```

## Coding conventions

- **Core RAG library stays stdlib-only** so it imports and tests offline. Heavy/optional
  deps (openai, qdrant-client, sentence-transformers, bs4, pdfplumber) are imported
  **lazily inside functions**, never at module top level.
- New providers plug in behind the existing factories (`get_embedder`, `get_reranker`,
  `get_generator`, `load_store`) — don't branch on provider names in the pipeline.
- Keep line length ~100 chars; prefer clear names over cleverness.
- Add a test for any new behaviour in `backend/tests/`.

## Branch & PR workflow

1. Branch off `main` (`feature/...`, `fix/...`, `docs/...`).
2. Ensure `pytest` **and** `eval/run_eval.py` pass locally.
3. Open a PR. CI runs tests + eval automatically.
4. **CI/CD and deploy config** (`.github/workflows/*`, `render.yaml`) must always go
   through a PR — never pushed directly to `main`.

## Data / legal contributions

When adding to the corpus:
- Use **official/primary sources** only (CBIC, Income Tax Dept, CBDT).
- Every chunk needs `effective_date` + `source_url`.
- Never delete superseded law — set `superseded: true` and `superseded_by`.
- Log the change in `ingestion/CHANGELOG.md`.

## Disclaimer

TaxSaathi is informational and not a substitute for a registered CA. Keep the
disclaimers intact in code and UI.
