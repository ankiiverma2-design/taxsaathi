"""The RAG pipeline: the 6-step request flow, assembled once at startup.

    1. detect language
    2. input guardrail
    3. hybrid retrieve
    4. rerank
    5. grounded generation (streaming)
    6. output guardrail (grounding gate, citations, disclaimer)

`answer_stream` yields structured events so the API layer can forward them as
Server-Sent Events to the frontend.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

from .config import Settings
from .lang import resolve_language
from .models import Source
from .rag import generate, guardrails, prompts
from .rag.embeddings import get_embedder
from .rag.generate import get_generator
from .rag.rerank import get_reranker
from .rag.retrieve import HybridRetriever
from .store import load_store


@dataclass
class Event:
    type: str  # token | sources | meta | done
    data: dict


class Pipeline:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.store = load_store(settings.corpus_path, settings.vector_backend, settings)
        self.embedder = get_embedder(
            settings.embedding_provider, settings.embedding_model, settings.llm_api_key
        )
        # If the store already holds dense vectors (Qdrant/pgvector), reuse them so
        # we don't re-embed the whole corpus on boot.
        doc_vectors = self.store.doc_vectors() if hasattr(self.store, "doc_vectors") else None
        self.retriever = HybridRetriever(
            self.store.all_chunks(), self.embedder, fusion=settings.fusion,
            doc_vectors=doc_vectors,
        )
        self.reranker = get_reranker(
            settings.reranker_provider, settings.reranker_model, settings.cohere_api_key
        )
        self.generator = get_generator(
            settings.llm_provider, settings.llm_model,
            settings.llm_api_key, settings.llm_temperature,
        )

    def answer_stream(self, message: str, language: str = "auto") -> Iterator[Event]:
        # 1. language
        lang = resolve_language(language, message)

        # 2. input guardrail
        ok, reason = guardrails.check_input(message)
        if not ok:
            text = (guardrails.evasion_message(lang) if reason == "evasion"
                    else prompts.refusal(lang))
            yield Event("token", {"text": text})
            yield Event("meta", {"grounded": False, "confidence": "none",
                                 "refused": True, "language": lang})
            yield Event("done", {})
            return

        # 3. retrieve  +  4. rerank
        candidates = self.retriever.retrieve(message, top_k=self.settings.retrieve_top_k)
        reranked = self.reranker.rerank(message, candidates, top_k=self.settings.rerank_top_k)

        # 6a. grounding gate (before generating). Use IDF-weighted query coverage of
        # the best few chunks as the "do we actually have an answer?" signal.
        gscore = max(
            (self.retriever.grounding_score(message, s.chunk) for s in reranked[:3]),
            default=0.0,
        )
        grounded, confidence = guardrails.assess_grounding(
            gscore, self.settings.min_grounding_score
        )
        if not grounded:
            yield Event("token", {"text": prompts.refusal(lang)})
            yield Event("meta", {"grounded": False, "confidence": "none",
                                 "refused": True, "language": lang})
            yield Event("done", {})
            return

        # 5. generate (streaming, grounded + cited)
        context = prompts.build_context(reranked)
        system = prompts.system_prompt(lang)
        user = prompts.user_prompt(message, context)

        produced = ""
        for tok in self.generator.stream(system, user, lang):
            produced += tok
            yield Event("token", {"text": tok})

        # 6b. output guardrails ---------------------------------------------------
        # (i) deterministic numeric guard: every rate/amount/date in the answer must
        #     appear in the retrieved context. Catches hallucinated figures.
        numbers_ok, unsupported = guardrails.verify_numbers(produced, context)
        # (ii) optional LLM self-check (prod): is every claim supported by context?
        claims_ok = True
        if self.settings.self_check:
            claims_ok = generate.llm_self_check(
                self.settings.llm_provider, self.settings.llm_model,
                self.settings.llm_api_key, produced, context,
            )
        verified = numbers_ok and claims_ok
        if not verified:
            confidence = "low"
            yield Event("token", {"text": "\n\n" + guardrails.output_warning(lang)})

        # 6c. append disclaimer
        yield Event("token", {"text": "\n\n" + prompts.disclaimer(lang)})

        # emit sources (only those actually cited, if any citations exist)
        cited = guardrails.citation_coverage(produced)
        sources = self._build_sources(reranked, only_cited=cited > 0, produced=produced)
        yield Event("sources", {"sources": [s.to_dict() for s in sources]})
        yield Event("meta", {"grounded": True, "confidence": confidence,
                             "refused": False, "verified": verified,
                             "unsupported_numbers": unsupported, "language": lang})
        yield Event("done", {})

    @staticmethod
    def _build_sources(reranked, only_cited: bool, produced: str) -> list[Source]:
        out: list[Source] = []
        for i, s in enumerate(reranked, 1):
            if only_cited and f"[Source {i}]" not in produced:
                continue
            c = s.chunk
            snippet = c.text if len(c.text) <= 320 else c.text[:317] + "..."
            out.append(Source(
                n=i, law=c.law, section=c.section, title=c.title,
                snippet=snippet, source_url=c.source_url, effective_date=c.effective_date,
            ))
        return out
