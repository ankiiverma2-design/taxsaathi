# Frontend

The production frontend is built in **Lovable** (React). This folder contains:

- `demo.html` — a zero-dependency test client. Open it in a browser, point it at your
  running backend (`http://localhost:8000`), and chat. Use it to verify the backend +
  SSE streaming before/while building the Lovable UI.

## Quick test

```bash
# 1. start the backend (see backend/README.md)
cd ../backend && uvicorn app.main:app --reload

# 2. open frontend/demo.html in your browser (double-click, or serve it)
#    set Backend URL = http://localhost:8000 and ask a question
```

---

## Building the real UI in Lovable

Point Lovable at your deployed backend base URL and implement these screens/behaviours.
The frontend stays "dumb": it never talks to the LLM or vector DB directly — all keys,
prompts and guardrails live in the backend.

### API contract (what to call)

`POST {API_BASE}/chat` — request body:
```json
{ "message": "GST registration ka threshold kya hai?", "language": "auto",
  "conversation_id": "optional-uuid" }
```
Response is a **Server-Sent Events** stream with four event types:
- `token`  → `{ "text": "..." }`  (append to the current answer as it streams)
- `sources`→ `{ "sources": [ { n, law, section, title, snippet, source_url, effective_date } ] }`
- `meta`   → `{ grounded, confidence, refused, language, conversation_id }`
- `done`   → `{}`

`POST {API_BASE}/feedback` — `{ conversation_id, message_id, rating: "up"|"down", comment? }`

### UI checklist
1. **Chat screen** — streaming answers (render `token` events live).
2. **Citation cards** — render the `sources` event as expandable cards (Act, section,
   snippet, "View source" link, effective date). This is the trust feature — make it prominent.
3. **Language switcher** — dropdown sets the `language` field (`auto` default).
4. **Disclaimer** — persistent banner + the per-answer disclaimer that the backend appends.
5. **Feedback** — 👍/👎 on each answer → `POST /feedback`.
6. **Refusal state** — when `refused: true`, style the message differently (it's a
   "couldn't find this / consult a CA" response, not an answer).

### SSE consumption snippet (reference)
See `demo.html` for a complete, working `fetch` + `ReadableStream` SSE parser you can
adapt into a React hook.

### CORS
Add your Lovable app origin to `ALLOWED_ORIGINS` in the backend `.env`.
