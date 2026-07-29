from app.config import settings
from app.rag.embeddings import get_embedder
from app.rag.retrieve import HybridRetriever
from app.store import InMemoryStore


def _retriever():
    store = InMemoryStore.from_jsonl(settings.corpus_path)
    return store, HybridRetriever(store.all_chunks(), get_embedder("dev", "", ""))


def test_retrieves_relevant_chunk_top():
    _, r = _retriever()
    top = r.retrieve("GST registration threshold turnover", top_k=5)
    top_ids = [s.chunk.id for s in top[:3]]
    # Both s22 and the 40-lakh notification are correct threshold sources; require
    # the core section to appear among the top hits.
    assert "cgst-s22-registration-threshold" in top_ids


def test_keyword_identifier_match():
    _, r = _retriever()
    top = r.retrieve("Section 44AD presumptive", top_k=5)
    assert any(s.chunk.id == "itax-s44ad-presumptive" for s in top[:3])


def test_grounding_high_for_relevant_low_for_irrelevant():
    store, r = _retriever()
    s22 = store.get("cgst-s22-registration-threshold")
    high = r.grounding_score("GST registration threshold turnover", s22)
    low = r.grounding_score("imported luxury yachts tonnage scheme", s22)
    assert high > 0.5
    assert low < 0.2
    assert high > low
