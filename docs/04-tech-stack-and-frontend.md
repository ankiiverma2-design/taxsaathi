# 04 — Tech Stack, Costs & Lovable Frontend Integration

## 1. Recommended stack (pragmatic, cheap to start, scalable)

| Layer | Recommendation | Why |
|-------|----------------|-----|
| **Frontend** | **Lovable** (React + Tailwind + shadcn/ui) | Fast to build; talks to backend over REST/SSE |
| **Backend** | **FastAPI (Python)** | Best RAG ecosystem; async; easy streaming |
| **Vector DB** | **Qdrant** (self-host/cloud) *or* **pgvector on Supabase** | Qdrant = best hybrid search; Supabase = one DB for everything |
| **Embeddings** | **`BAAI/bge-m3`** (multilingual, open) *or* OpenAI `text-embedding-3-large` | bge-m3 handles Indian languages well and is free to self-host |
| **Reranker** | **`bge-reranker-v2-m3`** *or* Cohere Rerank | Big precision boost |
| **LLM (generation)** | **GPT-4o** or **Claude**; evaluate **Sarvam** / **Krutrim** for Indian-language nativeness | Test all on your goldset before committing |
| **Language detect** | `fasttext-langdetect` / `langdetect` | Cheap, offline |
| **Ingestion** | Python (`unstructured`, `pdfplumber`, `camelot`, `BeautifulSoup`) | Handles messy PDFs/tables |
| **Hosting (backend)** | Render / Railway / Fly.io (MVP) → containers on a cloud later | Simple deploys, cheap |
| **Auth (Phase 2+)** | Supabase Auth / Clerk | Only when you add accounts |
| **Observability** | Langfuse / Helicone + structured logs | Track cost, latency, feedback, eval |

> **One-DB simplicity option:** Supabase = Postgres + `pgvector` + Auth + storage. Great if you
> want to minimize moving parts at MVP. Move to dedicated Qdrant when hybrid-search quality or
> scale demands it.

---

## 2. Rough cost picture (MVP scale)

Assume you self-host embeddings + reranker (free compute aside) and pay only for the generation
LLM and hosting.

- **Embeddings:** one-time at ingest + tiny per-query cost (or free if self-hosted). Negligible.
- **Generation LLM:** the main cost. With GPT-4o-class models and ~5 chunks of context, budget
  roughly **₹1–4 per answered question**. Aggressively cache identical queries.
- **Hosting:** a small backend instance + vector DB ≈ low **$X/month** at MVP scale
  (Render/Railway free-ish tiers to start).
- **Levers to cut cost:** cache FAQs, use a smaller/cheaper model for input-guardrail and
  language detection, only call the expensive model for the final generation.

Track cost-per-query from day one via observability — it's a core unit economic.

---

## 3. Backend API contract (what Lovable calls)

Keep the frontend dumb; the backend owns all RAG logic.

### `POST /chat` (streaming via SSE)

**Request:**
```json
{
  "message": "GST registration ka threshold kya hai?",
  "language": "auto",            // or "hi", "en", "ta", ...
  "conversation_id": "uuid-optional",
  "history": [                   // optional, last few turns for context
    { "role": "user", "content": "..." },
    { "role": "assistant", "content": "..." }
  ]
}
```

**Streamed response events (SSE):**
```
event: token      data: {"text": "GST "}
event: token      data: {"text": "रजिस्ट्रेशन "}
...
event: sources    data: {"sources": [
  {"n":1,"law":"CGST Act 2017","section":"22","title":"Persons liable to register",
   "snippet":"…","source_url":"https://…","effective_date":"2017-07-01"}
]}
event: meta       data: {"grounded": true, "confidence": "high", "conversation_id":"uuid"}
event: done       data: {}
```

### `POST /feedback`
```json
{ "conversation_id": "uuid", "message_id": "uuid", "rating": "up|down", "comment": "optional" }
```

### `GET /health` — liveness for hosting.

> Design principle: the frontend never talks to the LLM or vector DB directly. All keys, prompts,
> and guardrails live in the backend. This keeps secrets safe and lets you change models without
> touching Lovable.

---

## 4. Wiring Lovable to the backend

In Lovable, build the UI and point it at your backend base URL (store it as an env/config value):

1. **Chat screen:** message list + input box + send button. Render assistant messages as they
   stream in.
2. **Citation cards:** when the `sources` event arrives, render expandable cards under the
   answer (Act, section, snippet, "View source" link, effective date).
3. **Language switcher:** a dropdown that sets the `language` field (`auto` by default).
4. **Disclaimer banner:** persistent, plus the per-answer disclaimer from the backend.
5. **Feedback:** 👍/👎 on each answer → `POST /feedback`.

**Consuming SSE in the frontend (concept):**
```js
const res = await fetch(`${API_BASE}/chat`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ message, language, conversation_id }),
});
const reader = res.body.getReader();
const decoder = new TextDecoder();
// read chunks, parse SSE "event:"/"data:" lines,
// append tokens to the current message, render sources on the "sources" event.
```

**CORS:** enable your Lovable app's origin in the FastAPI CORS middleware.

**Secrets:** LLM/API keys live ONLY in the backend environment — never in the Lovable frontend.

---

## 5. Environment variables (backend `.env`)

```
LLM_PROVIDER=openai            # openai | anthropic | sarvam | ...
LLM_API_KEY=...
LLM_MODEL=gpt-4o
EMBEDDING_MODEL=BAAI/bge-m3
VECTOR_DB_URL=...              # Qdrant URL or Supabase/pg connection string
VECTOR_DB_API_KEY=...
RERANKER_MODEL=BAAI/bge-reranker-v2-m3
ALLOWED_ORIGINS=https://your-lovable-app.lovable.app
```
