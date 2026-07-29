import pytest

from app.config import settings
from app.store import InMemoryStore, load_store


def test_seed_corpus_loads():
    store = InMemoryStore.from_jsonl(settings.corpus_path)
    assert len(store) >= 15
    assert store.get("cgst-s22-registration-threshold") is not None


def test_missing_corpus_raises():
    with pytest.raises(FileNotFoundError):
        InMemoryStore.from_jsonl("/no/such/corpus.jsonl")


def test_unknown_backend_raises():
    with pytest.raises(ValueError):
        load_store(settings.corpus_path, backend="does-not-exist")
