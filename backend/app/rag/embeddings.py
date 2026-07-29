"""Embedding providers.

- `dev`    : deterministic, dependency-free hashing embedding. Not semantically
             strong, but lets the full pipeline run offline and reproducibly.
- `openai` : text-embedding-3-* via the OpenAI SDK (production).
- `local`  : sentence-transformers (e.g. BAAI/bge-m3) for self-hosted multilingual.

All providers expose `embed(texts) -> list[list[float]]`.
"""
from __future__ import annotations

import hashlib
import math
import re

_TOKEN_RE = re.compile(r"[0-9a-zA-Z\u0900-\u0d7f]+", re.UNICODE)
_DEV_DIM = 256


def tokenize(text: str) -> list[str]:
    """Unicode-aware tokenizer that keeps Indian-script runs and alnum tokens."""
    return _TOKEN_RE.findall(text.lower())


class DevEmbedder:
    """Hashing bag-of-words embedding into a fixed-dim L2-normalized vector."""

    dim = _DEV_DIM

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(t) for t in texts]

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for tok in tokenize(text):
            h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
            idx = h % self.dim
            sign = 1.0 if (h >> 8) & 1 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]


class OpenAIEmbedder:  # pragma: no cover - requires network + SDK
    def __init__(self, model: str, api_key: str):
        from openai import OpenAI

        self.client = OpenAI(api_key=api_key)
        self.model = model

    def embed(self, texts: list[str]) -> list[list[float]]:
        resp = self.client.embeddings.create(model=self.model, input=texts)
        return [d.embedding for d in resp.data]


class LocalEmbedder:  # pragma: no cover - requires sentence-transformers
    def __init__(self, model: str):
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [v.tolist() for v in self.model.encode(texts, normalize_embeddings=True)]


def get_embedder(provider: str, model: str, api_key: str):
    if provider == "openai":
        return OpenAIEmbedder(model, api_key)
    if provider == "local":
        return LocalEmbedder(model)
    return DevEmbedder()


def cosine(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b))  # inputs are L2-normalized
