"""Lightweight observability: append structured JSON lines to a log file.

Every turn (question, retrieved sources, grounding, latency) and every piece of
feedback is logged. This log is your evaluation goldmine: mine 👎 answers weekly
to find corpus gaps and prompt regressions. Swap this for Langfuse/Helicone in
production by reimplementing the two functions below.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

_LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
_LOG_DIR.mkdir(exist_ok=True)
_TURNS = _LOG_DIR / "turns.jsonl"
_FEEDBACK = _LOG_DIR / "feedback.jsonl"


def _append(path: Path, record: dict) -> None:
    try:
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:  # pragma: no cover - telemetry must never break a request
        pass


def log_turn(conversation_id: str, question: str, answer: str, meta: dict,
             sources: list, latency_ms: int) -> None:
    _append(_TURNS, {
        "ts": time.time(),
        "conversation_id": conversation_id,
        "question": question,
        "answer": answer,
        "grounded": meta.get("grounded"),
        "confidence": meta.get("confidence"),
        "refused": meta.get("refused"),
        "language": meta.get("language"),
        "source_ids": [s.get("law", "") + " " + s.get("section", "") for s in sources],
        "latency_ms": latency_ms,
    })


def log_feedback(conversation_id: str, message_id: str | None,
                 rating: str, comment: str | None) -> None:
    _append(_FEEDBACK, {
        "ts": time.time(),
        "conversation_id": conversation_id,
        "message_id": message_id,
        "rating": rating,
        "comment": comment,
    })
