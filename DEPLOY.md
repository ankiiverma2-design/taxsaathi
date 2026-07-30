# Deploying TaxSaathi

A step-by-step walkthrough: deploy the **backend on Render**, then point the
**Lovable frontend** at it. You can go live in **dev mode** (no API keys, answers
from the seed corpus) and upgrade to production providers later.

---

## Part 1 — Backend on Render

### Prerequisites
- The repo pushed to GitHub (done: `ankiiverma2-design/taxsaathi`).
- `render.yaml` present on the `main` branch (merge the Render blueprint PR).
- A free [Render](https://render.com) account.

### Step 1 — Make sure `render.yaml` is on `main`
Render Blueprints read `render.yaml` from the **default branch**. Merge the blueprint
PR so the file lands on `main`. (If Render says *"Blueprint file render.yaml not found
on main branch"*, this is the missing step.)

### Step 2 — Create the Blueprint
1. Render Dashboard → **New** → **Blueprint**.
2. Connect your GitHub account and select the `taxsaathi` repo.
3. Render reads `render.yaml` and shows the `taxsaathi-backend` web service.
4. Click **Apply** / **Create**. The first build runs
   `pip install -r requirements.txt` and starts `uvicorn app.main:app`.

### Step 3 — Verify it's live
Once deployed you get a URL like `https://taxsaathi-backend.onrender.com`.

```bash
curl https://taxsaathi-backend.onrender.com/health
# {"status":"ok","mode":"dev","corpus_chunks":15,"llm_provider":"mock"}

curl -N -X POST https://taxsaathi-backend.onrender.com/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"What is the GST registration threshold?","language":"en"}'
```

> **Note on the free plan:** the service sleeps after inactivity, so the first request
> after idle can take ~30–60s to wake. Upgrade the plan to avoid cold starts.

### Step 4 — Set CORS for your frontend
In the Render dashboard → your service → **Environment**, set:
```
ALLOWED_ORIGINS = https://your-app.lovable.app
```
(Comma-separate multiple origins.) Redeploy for it to take effect.

### Step 5 (later) — Switch to production providers
When you're ready to use a real LLM + vector DB, set these in the Render dashboard
(the secret ones are `sync: false` in `render.yaml`, so they live only in Render):

```
APP_MODE            = prod
LLM_PROVIDER        = openai          # or anthropic
LLM_API_KEY         = sk-...          # (secret)
EMBEDDING_PROVIDER  = openai          # or local (bge-m3)
VECTOR_BACKEND      = qdrant
QDRANT_URL          = https://...     # your Qdrant Cloud URL
QDRANT_API_KEY      = ...             # (secret)
RERANKER_PROVIDER   = cohere          # or local
COHERE_API_KEY      = ...             # (secret)
```
Then **populate Qdrant** by running the ingestion pipeline against it (see
`ingestion/README.md`): `python run_ingest.py --backend qdrant`.

---

## Part 2 — Frontend on Lovable

### Step 1 — Set the backend URL
In your Lovable project, store the backend base URL as a config/env value, e.g.
`API_BASE = https://taxsaathi-backend.onrender.com`.

### Step 2 — Build the chat UI
Follow `frontend/README.md`. The screens/behaviours you need:
1. **Chat** — stream assistant tokens as they arrive.
2. **Citation cards** — render the `sources` event (Act, section, snippet, source link,
   effective date). This is the trust feature — make it prominent.
3. **Language switcher** — sets the `language` field (`auto` by default).
4. **Disclaimer** — persistent banner + the per-answer disclaimer the backend appends.
5. **Feedback** — 👍/👎 → `POST /feedback`.
6. **Refused state** — style `refused: true` answers differently.

### Step 3 — Consume the SSE stream
The endpoint contract is in [`docs/API.md`](docs/API.md), and a complete, working
`fetch` + `ReadableStream` SSE parser is in `frontend/demo.html` — adapt it into a
React hook.

### Step 4 — Test end to end
Open the Lovable preview, ask *"GST registration ka threshold kya hai?"*, and confirm
you get a streamed, cited answer. Ask about something out of scope (e.g. *"customs duty
on electronics"*) and confirm it **refuses** rather than guessing.

---

## Alternative: Docker anywhere

The repo ships a `Dockerfile` and `docker-compose.yml` (backend + Qdrant), so you can
deploy the same image to Railway, Fly.io, a VM, or any container host:

```bash
docker compose up --build      # backend on :8000, Qdrant on :6333
```

---

## Deploy checklist

- [ ] `render.yaml` merged to `main`
- [ ] Render Blueprint created and build succeeded
- [ ] `/health` returns `status: ok`
- [ ] `ALLOWED_ORIGINS` set to the Lovable app URL
- [ ] Lovable `API_BASE` points at the Render URL
- [ ] A grounded question returns a cited answer; an out-of-scope question refuses
- [ ] (Prod) providers configured + Qdrant populated via ingestion
