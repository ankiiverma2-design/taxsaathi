"""Reranking of retrieved candidates.

Dev mode uses a lexical-overlap reranker (token Jaccard + identifier boost) that
needs no model and meaningfully improves precision over raw fusion. Production
should use a cross-encoder (bge-reranker-v2-m3) or Cohere Rerank -- both plug in
behind `get_reranker`.
"""
from __future__ import annotations

import re

from ..models import Scored
from .embeddings import tokenize

_ID_RE = re.compile(r"\b(?:section|sec|s|rule|notification|form|gstr|itr)\s?[-]?\s?\w*\d+\w*\b", re.I)


class DevReranker:
    def rerank(self, query: str, candidates: list[Scored], top_k: int) -> list[Scored]:
        q_tokens = set(tokenize(query))
        q_ids = {m.group(0).lower().replace(" ", "") for m in _ID_RE.finditer(query)}
        rescored: list[tuple[float, Scored]] = []
        for cand in candidates:
            c_text = f"{cand.chunk.breadcrumb()} {cand.chunk.title} {cand.chunk.text}"
            c_tokens = set(tokenize(c_text))
            overlap = len(q_tokens & c_tokens) / (len(q_tokens) or 1)
            c_ids = {m.group(0).lower().replace(" ", "") for m in _ID_RE.finditer(c_text)}
            id_boost = 0.5 if (q_ids and q_ids & c_ids) else 0.0
            # Blend the fusion score with lexical relevance signals.
            score = 0.6 * overlap + id_boost + 0.4 * cand.score
            rescored.append((score, Scored(chunk=cand.chunk, score=score,
                                           dense_rank=cand.dense_rank, sparse_rank=cand.sparse_rank)))
        rescored.sort(key=lambda t: t[0], reverse=True)
        return [s for _, s in rescored[:top_k]]


class CrossEncoderReranker:  # pragma: no cover - requires sentence-transformers
    def __init__(self, model: str):
        from sentence_transformers import CrossEncoder

        self.model = CrossEncoder(model)

    def rerank(self, query: str, candidates: list[Scored], top_k: int) -> list[Scored]:
        pairs = [[query, c.chunk.text] for c in candidates]
        scores = self.model.predict(pairs)
        ranked = sorted(zip(scores, candidates), key=lambda t: t[0], reverse=True)
        return [Scored(chunk=c.chunk, score=float(sc), dense_rank=c.dense_rank,
                       sparse_rank=c.sparse_rank) for sc, c in ranked[:top_k]]


def get_reranker(provider: str, model: str):
    if provider == "local":
        return CrossEncoderReranker(model)
    # 'cohere' would go here in production.
    return DevReranker()
