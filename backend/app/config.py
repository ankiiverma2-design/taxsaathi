"""Application configuration.

Uses pydantic-settings when available, but falls back to a plain
environment-variable reader so the core library can be imported and unit-tested
with only the Python standard library (important for the offline dev sandbox).
"""
from __future__ import annotations

import os
from pathlib import Path

# Load a .env file if python-dotenv is present (optional).
try:  # pragma: no cover - convenience only
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except Exception:  # pragma: no cover
    pass


def _get(key: str, default: str = "") -> str:
    return os.environ.get(key, default)


def _get_int(key: str, default: int) -> int:
    try:
        return int(os.environ.get(key, default))
    except (TypeError, ValueError):
        return default


def _get_float(key: str, default: float) -> float:
    try:
        return float(os.environ.get(key, default))
    except (TypeError, ValueError):
        return default


class Settings:
    """Runtime settings, read once from the environment."""

    def __init__(self) -> None:
        self.app_mode: str = _get("APP_MODE", "dev").lower()

        self.host: str = _get("HOST", "0.0.0.0")
        self.port: int = _get_int("PORT", 8000)
        self.allowed_origins: list[str] = [
            o.strip()
            for o in _get("ALLOWED_ORIGINS", "http://localhost:3000").split(",")
            if o.strip()
        ]

        # Corpus path is resolved relative to the backend dir if not absolute.
        raw_corpus = _get("CORPUS_PATH", "../ingestion/seed/gst_seed.jsonl")
        corpus = Path(raw_corpus)
        if not corpus.is_absolute():
            corpus = (Path(__file__).resolve().parent.parent / corpus).resolve()
        self.corpus_path: Path = corpus

        self.retrieve_top_k: int = _get_int("RETRIEVE_TOP_K", 20)
        self.rerank_top_k: int = _get_int("RERANK_TOP_K", 6)
        self.fusion: str = _get("FUSION", "rrf").lower()

        self.embedding_provider: str = _get("EMBEDDING_PROVIDER", "dev").lower()
        self.embedding_model: str = _get("EMBEDDING_MODEL", "text-embedding-3-large")

        self.vector_backend: str = _get("VECTOR_BACKEND", "inmemory").lower()
        self.qdrant_url: str = _get("QDRANT_URL")
        self.qdrant_api_key: str = _get("QDRANT_API_KEY")
        self.qdrant_collection: str = _get("QDRANT_COLLECTION", "taxsaathi")
        self.pg_dsn: str = _get("PG_DSN")

        self.llm_provider: str = _get("LLM_PROVIDER", "mock").lower()
        self.llm_model: str = _get("LLM_MODEL", "gpt-4o")
        self.llm_api_key: str = _get("LLM_API_KEY")
        self.llm_temperature: float = _get_float("LLM_TEMPERATURE", 0.1)

        self.reranker_provider: str = _get("RERANKER_PROVIDER", "dev").lower()
        self.reranker_model: str = _get("RERANKER_MODEL", "BAAI/bge-reranker-v2-m3")
        self.cohere_api_key: str = _get("COHERE_API_KEY")

        self.min_grounding_score: float = _get_float("MIN_GROUNDING_SCORE", 0.30)
        # Optional extra LLM call to verify claims are supported (prod, adds latency).
        self.self_check: bool = _get("SELF_CHECK", "false").lower() in ("1", "true", "yes")

    @property
    def is_dev(self) -> bool:
        return self.app_mode == "dev"


settings = Settings()
