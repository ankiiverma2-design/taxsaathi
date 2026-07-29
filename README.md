# TaxSaathi 🇮🇳 — Chat with Indian Tax Law

> An AI assistant that answers **GST & Income-Tax** questions for small business owners and
> junior accountants — in **Hindi, English, and regional languages** — grounded in real,
> **cited** Indian tax law.

**This is a RAG (Retrieval-Augmented Generation) system.** It does not rely on what an LLM
"remembers" about tax. It retrieves the actual legal text (Acts, Rules, circulars,
notifications, rate schedules), and forces the model to answer **only from that text, with
citations**. That is what makes it trustworthy instead of a confident hallucination machine.

---

## Why this exists

Small business owners and junior accountants in India face a daily wall of pain:
- Tax law is dense, in legal English, and changes constantly (Budget, GST Council, circulars).
- Professional CA advice is expensive and slow for small questions.
- Existing tools are English-only and assume expertise.

**The gap:** a fast, cheap, multilingual assistant that explains the law in plain language —
*and shows you exactly which section/notification it's quoting* so you can trust and verify it.

---

## Core principles (the "bulletproof" rules)

1. **Grounded or silent.** Every substantive answer must be backed by retrieved legal text. If
   the corpus doesn't contain the answer, the bot says so and suggests consulting a CA. It never
   guesses.
2. **Always cite.** Every answer surfaces the source snippets (Act + section, or notification
   number + date) so the user can verify.
3. **Freshness is a feature.** Every chunk of law carries an `effective_date` and `source_url`.
   The bot prefers current provisions and flags when law may have changed.
4. **Not a CA.** Clear disclaimers. The bot informs and explains; it does not file returns or
   give definitive advice on contentious/edge cases.
5. **Language-native.** Answer in the user's language, but always show the original English
   citation (legal text is authoritative in English).
6. **Evaluated, not vibes.** A test set of real tax questions with known answers gates every
   change to prompts, chunking, or models.

---

## Documentation index

| Doc | What's inside |
|-----|---------------|
| [`docs/01-architecture.md`](docs/01-architecture.md) | System design, components, the 6-step request flow |
| [`docs/02-data-pipeline.md`](docs/02-data-pipeline.md) | Sources, scraping, cleaning, chunking, embedding, freshness |
| [`docs/03-rag-and-guardrails.md`](docs/03-rag-and-guardrails.md) | Retrieval, reranking, prompts, anti-hallucination, evaluation |
| [`docs/04-tech-stack-and-frontend.md`](docs/04-tech-stack-and-frontend.md) | Stack choices, costs, and how Lovable connects to the backend |
| [`docs/05-roadmap.md`](docs/05-roadmap.md) | MVP scope, phased milestones, repo structure, definition of done |

---

## The 30-second architecture

```
Lovable Frontend (React chat UI)
        │  HTTPS / streaming
Backend API (FastAPI)
   ├─ detect language
   ├─ guardrail: is this a tax question?
   ├─ retrieve (semantic + keyword) from vector DB
   ├─ rerank top results
   ├─ generate answer (LLM) — grounded, cited, in user's language
   └─ guardrail: verify claims are supported; add disclaimer
        │
Vector DB (chunked tax law + metadata)  ← Ingestion pipeline keeps it current
```

---

## Quickstart

```bash
# Dev mode — no API keys, fully offline (answers from the seed corpus)
cd backend
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload          # http://localhost:8000
# then open ../frontend/demo.html in a browser and ask a question

# or run the whole stack (backend + Qdrant) with Docker
docker compose up --build

# run the tests + evaluation
cd backend && python -m pytest
python eval/run_eval.py                 # gates on retrieval + refusal metrics
```

## Status

- [x] Phase 0 — Planning & docs
- [x] Phase 1 (core) — grounded + cited RAG, GST + Hindi/English, seed corpus,
      guardrails (input filter, grounding gate, numeric verifier), streaming API,
      demo client, **tests + CI + eval harness (100% retrieval, 1.00 citation, 6/6 refusal)**
- [x] Production wiring — OpenAI/Anthropic LLMs, bge/OpenAI embeddings, Qdrant/pgvector
      stores, cross-encoder/Cohere rerankers, Dockerfile + docker-compose (all behind config)
- [ ] Phase 1 (data) — run the ingestion pipeline against official sources to replace
      the hand-written seed corpus with verbatim, dated, verified law
- [ ] Phase 2 — more languages, conversation memory, historical-period queries
- [ ] Phase 3 — freshness automation, accounts, personalization, feedback loop

See [`docs/05-roadmap.md`](docs/05-roadmap.md) for details.

---

## ⚖️ Disclaimer

TaxSaathi is an informational tool. It is **not** a substitute for advice from a registered
Chartered Accountant or tax professional, and it does not constitute legal or financial advice.
Always verify against the official source and consult a professional before filing or making
decisions.
