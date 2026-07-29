"""FastAPI application: the online API the Lovable frontend talks to.

Endpoints:
  GET  /health        liveness
  POST /chat          Server-Sent Events stream of the grounded answer
  POST /feedback      capture 👍/👎 for the eval/feedback loop

The heavy lifting lives in `pipeline.Pipeline`; this module is a thin transport
layer that maps pipeline Events to SSE frames.
"""
from __future__ import annotations

import json
import time
import uuid

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .config import settings
from .pipeline import Pipeline
from .telemetry import log_feedback, log_turn

app = FastAPI(title="TaxSaathi API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Built once at startup: loads the corpus and constructs the retriever/generator.
pipeline = Pipeline(settings)


class ChatTurn(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    language: str = "auto"
    conversation_id: str | None = None
    history: list[ChatTurn] = Field(default_factory=list)


class FeedbackRequest(BaseModel):
    conversation_id: str
    message_id: str | None = None
    rating: str  # "up" | "down"
    comment: str | None = None


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "mode": settings.app_mode,
        "corpus_chunks": len(pipeline.store.all_chunks()),
        "llm_provider": settings.llm_provider,
    }


@app.post("/chat")
def chat(req: ChatRequest) -> StreamingResponse:
    conversation_id = req.conversation_id or str(uuid.uuid4())
    started = time.time()

    def event_generator():
        answer_text = ""
        meta: dict = {}
        sources: list = []
        for ev in pipeline.answer_stream(req.message, req.language):
            if ev.type == "token":
                answer_text += ev.data.get("text", "")
            elif ev.type == "meta":
                meta = ev.data
                ev.data["conversation_id"] = conversation_id
            elif ev.type == "sources":
                sources = ev.data.get("sources", [])
            yield _sse(ev.type, ev.data)
        # fire-and-forget telemetry after the stream completes
        log_turn(
            conversation_id=conversation_id,
            question=req.message,
            answer=answer_text,
            meta=meta,
            sources=sources,
            latency_ms=int((time.time() - started) * 1000),
        )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/feedback")
def feedback(req: FeedbackRequest) -> dict:
    log_feedback(req.conversation_id, req.message_id, req.rating, req.comment)
    return {"status": "recorded"}
