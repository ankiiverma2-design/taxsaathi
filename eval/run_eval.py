"""Evaluation harness. Gate every prompt/chunking/model change on these metrics.

Metrics:
  retrieval_hit_rate : was an expected source in the retrieved top-k?
  citation_recall    : fraction of expected sources that made the reranked set
  refusal_accuracy   : did the bot correctly refuse the unanswerable questions?

Runs fully offline against the dev pipeline. Usage:

    cd backend && python -m app  # (not needed)
    python eval/run_eval.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# Make the backend package importable.
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.config import settings  # noqa: E402
from app.pipeline import Pipeline  # noqa: E402


def load_goldset(path: Path) -> list[dict]:
    items = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("//"):
            items.append(json.loads(line))
    return items


def run() -> int:
    goldset = load_goldset(Path(__file__).parent / "goldset.jsonl")
    pipe = Pipeline(settings)

    retrieval_hits = 0
    retrieval_total = 0
    citation_recall_sum = 0.0
    citation_recall_n = 0
    refusal_correct = 0
    refusal_total = 0

    print(f"Running {len(goldset)} eval cases against {len(pipe.store.all_chunks())} chunks\n")

    for case in goldset:
        q = case["question"]
        expected = set(case.get("expected_sources", []))
        should_refuse = case.get("should_refuse", False)

        # Reconstruct retrieval + rerank exactly as the pipeline does.
        candidates = pipe.retriever.retrieve(q, top_k=settings.retrieve_top_k)
        reranked = pipe.reranker.rerank(q, candidates, top_k=settings.rerank_top_k)
        reranked_ids = [s.chunk.id for s in reranked]

        # Did the pipeline refuse? Replay the event stream and inspect meta.
        refused = False
        for ev in pipe.answer_stream(q, case.get("language", "auto")):
            if ev.type == "meta":
                refused = ev.data.get("refused", False)

        if should_refuse:
            refusal_total += 1
            ok = refused
            refusal_correct += int(ok)
            print(f"[{'PASS' if ok else 'FAIL'}] {case['id']} (refuse) -> refused={refused}")
            continue

        # Answerable case: retrieval + citation metrics
        retrieval_total += 1
        hit = bool(expected & set(reranked_ids))
        retrieval_hits += int(hit)

        found = expected & set(reranked_ids)
        recall = (len(found) / len(expected)) if expected else 0.0
        citation_recall_sum += recall
        citation_recall_n += 1

        status = "PASS" if hit else "FAIL"
        print(f"[{status}] {case['id']} ({case.get('language')}) "
              f"top={reranked_ids[:3]} expected={sorted(expected)}")

    print("\n================ SUMMARY ================")
    if retrieval_total:
        print(f"Retrieval hit rate : {retrieval_hits}/{retrieval_total} "
              f"({100*retrieval_hits/retrieval_total:.0f}%)")
    if citation_recall_n:
        print(f"Citation recall    : {citation_recall_sum/citation_recall_n:.2f}")
    if refusal_total:
        print(f"Refusal accuracy   : {refusal_correct}/{refusal_total} "
              f"({100*refusal_correct/refusal_total:.0f}%)")

    # Non-zero exit if any hard failure, so CI can gate on it.
    failed = (retrieval_hits < retrieval_total) or (refusal_correct < refusal_total)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(run())
