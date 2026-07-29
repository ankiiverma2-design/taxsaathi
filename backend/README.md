# TaxSaathi backend

FastAPI service implementing the grounded, cited RAG pipeline.

## Run in dev mode (no API keys, fully offline)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # defaults are dev-mode; no keys needed
uvicorn app.main:app --reload
```

- `GET  /health`  → status + corpus size
- `POST /chat`    → SSE stream of a grounded answer (see frontend/README.md)
- `POST /feedback`→ record 👍/👎

Test it with `frontend/demo.html`, or:

```bash
curl -N -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"What is the GST registration threshold?","language":"en"}'
```

## Run the evaluation

```bash
python eval/run_eval.py     # from repo root; gates on retrieval + refusal metrics
```

## Going to production

Set these in `.env` (see `.env.example` for all options):

```
APP_MODE=prod
LLM_PROVIDER=openai            # or anthropic
LLM_API_KEY=sk-...
EMBEDDING_PROVIDER=openai      # or local (bge-m3)
VECTOR_BACKEND=qdrant          # implement QdrantStore (store.py)
QDRANT_URL=...  QDRANT_API_KEY=...
RERANKER_PROVIDER=local        # bge-reranker-v2-m3
```
Then uncomment the relevant optional dependencies in `requirements.txt`.

## Architecture

The request flow (language → input guardrail → hybrid retrieve → rerank → grounded
generate → output guardrail) lives in `app/pipeline.py`. Each stage is a swappable
module under `app/rag/`. Dev mode uses pure-Python implementations so everything runs
offline; production providers plug in behind the same interfaces. See the top-level
`docs/` for the full design.
