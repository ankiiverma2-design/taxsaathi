"""Hybrid retrieval: dense (embeddings) + sparse (BM25), fused with RRF.

Sparse retrieval is a pure-python BM25 so exact identifiers like "Section 44AD",
"GSTR-3B" or "Notification 12/2017" are matched precisely -- something dense
embeddings routinely miss. Dense retrieval catches paraphrased/conceptual and
multilingual queries. Reciprocal Rank Fusion merges the two rankings robustly
without needing to calibrate their score scales.
"""
from __future__ import annotations

import math
from collections import Counter

from ..models import Chunk, Scored
from .embeddings import cosine, tokenize

# Small English + romanized/Devanagari Hindi stopword set for grounding scoring.
STOPWORDS = {
    "the", "is", "a", "an", "of", "to", "on", "in", "for", "and", "or", "what",
    "when", "how", "do", "i", "my", "me", "under", "are", "does", "which", "can",
    "with", "at", "be", "it", "this", "that", "will", "should", "about", "need",
    # romanized Hindi
    "kya", "hai", "hain", "ke", "ki", "ka", "ko", "liye", "mein", "me", "aur",
    "kitni", "kitna", "milti", "milta", "kaise", "kab", "se", "par", "kaun",
}


class BM25:
    """Okapi BM25 over the corpus (pure python)."""

    def __init__(self, docs_tokens: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.docs_tokens = docs_tokens
        self.N = len(docs_tokens)
        self.doc_len = [len(d) for d in docs_tokens]
        self.avgdl = (sum(self.doc_len) / self.N) if self.N else 0.0
        self.tf: list[Counter] = [Counter(d) for d in docs_tokens]
        df: Counter = Counter()
        for toks in docs_tokens:
            for term in set(toks):
                df[term] += 1
        # idf with the standard BM25 +0.5 smoothing, floored at a small positive.
        self.idf: dict[str, float] = {
            term: max(1e-6, math.log(1 + (self.N - n + 0.5) / (n + 0.5)))
            for term, n in df.items()
        }

    def scores(self, query_tokens: list[str]) -> list[float]:
        out = [0.0] * self.N
        for i in range(self.N):
            tf = self.tf[i]
            dl = self.doc_len[i]
            denom_norm = self.k1 * (1 - self.b + self.b * dl / (self.avgdl or 1))
            s = 0.0
            for term in query_tokens:
                f = tf.get(term, 0)
                if not f:
                    continue
                s += self.idf.get(term, 0.0) * (f * (self.k1 + 1)) / (f + denom_norm)
            out[i] = s
        return out


class HybridRetriever:
    def __init__(
        self,
        chunks: list[Chunk],
        embedder,
        fusion: str = "rrf",
        doc_vectors: list[list[float]] | None = None,
    ):
        self.chunks = chunks
        self.embedder = embedder
        self.fusion = fusion
        # Index text = breadcrumb + title + body, so section headers are searchable.
        self._index_texts = [
            f"{c.breadcrumb()} {c.title} {c.text}".strip() for c in chunks
        ]
        self._doc_tokens = [tokenize(t) for t in self._index_texts]
        self.bm25 = BM25(self._doc_tokens)
        # Reuse vectors already stored in the vector DB when provided, so we don't
        # re-embed the whole corpus (and pay for it) on every process start.
        if doc_vectors is not None and len(doc_vectors) == len(chunks):
            self._doc_vectors = doc_vectors
        else:
            self._doc_vectors = embedder.embed(self._index_texts)

    @staticmethod
    def _rank_map(scores: list[float]) -> dict[int, int]:
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        return {doc_idx: rank for rank, doc_idx in enumerate(order)}

    def retrieve(self, query: str, top_k: int = 20, current_only: bool = True) -> list[Scored]:
        if not self.chunks:
            return []
        q_tokens = tokenize(query)
        sparse = self.bm25.scores(q_tokens)
        q_vec = self.embedder.embed([query])[0]
        dense = [cosine(q_vec, dv) for dv in self._doc_vectors]

        sparse_rank = self._rank_map(sparse)
        dense_rank = self._rank_map(dense)

        results: list[Scored] = []
        k_const = 60  # standard RRF constant
        for i, chunk in enumerate(self.chunks):
            if current_only and chunk.superseded:
                continue
            if self.fusion == "rrf":
                fused = 1.0 / (k_const + dense_rank[i] + 1) + 1.0 / (k_const + sparse_rank[i] + 1)
            else:  # simple weighted normalized sum fallback
                fused = 0.5 * dense[i] + 0.5 * sparse[i]
            results.append(
                Scored(chunk=chunk, score=fused, dense_rank=dense_rank[i], sparse_rank=sparse_rank[i])
            )

        results.sort(key=lambda s: s.score, reverse=True)
        return results[:top_k]

    def grounding_score(self, query: str, chunk: Chunk) -> float:
        """IDF-weighted coverage of the query's content terms by a chunk, in [0, 1].

        RRF fusion scores are nearly constant regardless of true relevance, so they
        make a poor "do we actually have an answer?" signal. This instead asks: what
        fraction of the query's *distinctive* terms (weighted by IDF) appear in the
        chunk? Rare query terms absent from the whole corpus (e.g. "yachts", "poem")
        carry maximum weight and are unmatched, driving the score down -> refusal.
        """
        all_terms = {t for t in tokenize(query) if t not in STOPWORDS and len(t) > 1}
        if not all_terms:
            return 0.0
        # Prefer language-agnostic (Latin/digit) content tokens when the query has
        # them, so code-mixed Hindi/Hinglish queries are graded on their tax terms
        # (GST, ITC, "44AD") rather than penalised for Devanagari grammar words.
        # Fully non-Latin queries fall back to all tokens -- a known dev-mode limit;
        # production translates the query into English for grounding (see docs 03).
        latin_terms = {t for t in all_terms if t.isascii()}
        q_terms = latin_terms or all_terms
        idf_max = max(self.bm25.idf.values()) if self.bm25.idf else 1.0
        chunk_tokens = set(tokenize(f"{chunk.breadcrumb()} {chunk.title} {chunk.text}"))
        num = den = 0.0
        for t in q_terms:
            w = self.bm25.idf.get(t, idf_max)  # unknown term => maximally distinctive
            den += w
            if t in chunk_tokens:
                num += w
        return (num / den) if den else 0.0
