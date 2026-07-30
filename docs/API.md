# API Reference

Base URL (local): `http://localhost:8000` · (Render): `https://<your-service>.onrender.com`

The backend is a FastAPI service. Interactive OpenAPI docs are auto-generated at
**`/docs`** (Swagger UI) and **`/redoc`** when the server is running.

All request/response bodies are JSON, except `/chat`, which returns a
**Server-Sent Events (SSE)** stream.

---

## `GET /health`

Liveness + basic status. Use for uptime checks and Render health checks.

**Response `200`**
```json
{
  "status": "ok",
  "mode": "dev",
  "corpus_chunks": 15,
  "llm_provider": "mock"
}
```

| Field | Type | Description |
|-------|------|-------------|
| `status` | string | Always `"ok"` when serving |
| `mode` | string | `dev` or `prod` (from `APP_MODE`) |
| `corpus_chunks` | int | Number of law chunks loaded into the store |
| `llm_provider` | string | Active generator: `mock` / `openai` / `anthropic` |

---

## `POST /chat`

Ask a tax question. Returns a **streamed** grounded, cited answer.

**Request body**

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `message` | string | ✅ | — | The user's question (any supported language) |
| `language` | string | ❌ | `"auto"` | `auto`, or an ISO code: `en`, `hi`, `ta`, `te`, `bn`, `gu`, `pa`, `kn`, `ml` |
| `conversation_id` | string | ❌ | generated | Stable id to group a conversation's turns |
| `history` | array | ❌ | `[]` | Prior turns: `[{ "role": "user"\|"assistant", "content": "..." }]` |

```json
{
  "message": "GST registration ka threshold kya hai?",
  "language": "auto",
  "conversation_id": "1b9d...optional"
}
```

**Response** — `200`, `Content-Type: text/event-stream`

The stream emits four event types. Each SSE frame is `event: <type>` + `data: <json>`.

### `token`
Incremental answer text — append to the current message as it arrives.
```
event: token
data: {"text": "GST "}
```

### `sources`
The citations behind the answer (only those actually cited are included when the
answer contains `[Source N]` markers). Render these as citation cards.
```
event: sources
data: {"sources": [
  {
    "n": 1,
    "law": "CGST Act 2017",
    "section": "22",
    "title": "Persons liable for registration",
    "snippet": "Under Section 22 ... exceeds Rs 20 lakh ...",
    "source_url": "https://cbic-gst.gov.in/central-tax.html",
    "effective_date": "2017-07-01"
  }
]}
```

### `meta`
Answer metadata. Arrives near the end of the stream.
```
event: meta
data: {
  "grounded": true,
  "confidence": "high",          // high | medium | low | none
  "refused": false,
  "verified": true,              // numeric/date guard (+ optional LLM self-check) passed
  "unsupported_numbers": [],     // figures in the answer NOT found in the sources
  "language": "en",
  "conversation_id": "1b9d..."
}
```

### `done`
End of stream.
```
event: done
data: {}
```

**Behaviour notes**
- **Refusal:** if the question is off-topic, an evasion request, or not covered by the
  corpus, the stream returns a short "couldn't find this / consult a CA" message with
  `meta.refused = true` and `grounded = false` — the bot never guesses.
- **Disclaimer:** every substantive answer ends with a localized "not a substitute for
  a CA" note.
- **Numeric guard:** if the answer states a figure absent from the sources,
  `meta.verified` is `false`, the figure appears in `unsupported_numbers`, and a caution
  note is appended.

**Consuming the stream (JS)** — see a complete parser in `frontend/demo.html`:
```js
const res = await fetch(`${API_BASE}/chat`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ message, language }),
});
const reader = res.body.getReader();
const decoder = new TextDecoder();
let buf = "";
while (true) {
  const { value, done } = await reader.read();
  if (done) break;
  buf += decoder.decode(value, { stream: true });
  const frames = buf.split("\n\n"); buf = frames.pop();
  for (const f of frames) {
    const type = f.match(/event: (.*)/)?.[1];
    const data = JSON.parse(f.match(/data: (.*)/)?.[1] || "{}");
    // handle type: "token" | "sources" | "meta" | "done"
  }
}
```

---

## `POST /feedback`

Record a thumbs up/down on an answer. Feeds the eval/feedback loop (logged via
`telemetry.py`).

**Request body**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `conversation_id` | string | ✅ | The conversation the rating belongs to |
| `message_id` | string | ❌ | Specific message being rated |
| `rating` | string | ✅ | `"up"` or `"down"` |
| `comment` | string | ❌ | Optional free-text feedback |

```json
{ "conversation_id": "1b9d...", "rating": "down", "comment": "threshold looked off" }
```

**Response `200`**
```json
{ "status": "recorded" }
```

---

## CORS

Cross-origin requests are allowed only from the origins in the `ALLOWED_ORIGINS`
environment variable (comma-separated). Set it to your Lovable app URL in production.

## Errors

Malformed request bodies return FastAPI's standard `422 Unprocessable Entity` with a
`detail` array describing the validation problem.
