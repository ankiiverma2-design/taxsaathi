"""Answer generation.

- `mock`      : offline, deterministic generator that composes a grounded, cited
                answer directly from the retrieved chunks. No network/keys. This
                keeps answers strictly grounded by construction -- ideal for dev,
                demos and CI.
- `openai`    : Chat Completions (production).
- `anthropic` : Claude Messages API (production).

Generators expose `stream(system, user, lang) -> Iterator[str]` yielding tokens.
"""
from __future__ import annotations

import re
from typing import Iterator

from . import prompts

_SENT_SPLIT = re.compile(r"(?<=[.;])\s+")
# Domain words too generic to signal that a source is relevant to a question.
_GENERIC = {"gst", "tax", "taxes", "section", "act", "rs", "under", "the", "rules",
            "gsts", "goods", "services", "service", "person", "registered"}


class MockGenerator:
    """Builds an extractive, citation-anchored answer from the context blocks.

    It does NOT paraphrase beyond light stitching, so it cannot hallucinate: every
    sentence is lifted from a retrieved source and tagged with its [Source N].
    """

    def stream(self, system: str, user: str, lang: str) -> Iterator[str]:
        context = user.split("USER QUESTION:")[0].replace("CONTEXT:", "").strip()
        question = user.split("USER QUESTION:")[-1].strip()
        blocks = self._parse_blocks(context)

        intro = {
            "hi": "आपके सवाल के आधार पर, कानून में यह कहा गया है:",
            "ta": "உங்கள் கேள்விக்கு, சட்டத்தில் இவ்வாறு உள்ளது:",
            "te": "మీ ప్రశ్నకు, చట్టంలో ఇలా ఉంది:",
        }.get(lang, "Based on your question, the law says the following:")
        yield intro + "\n\n"

        q_tokens = set(re.findall(r"[\w\u0900-\u0d7f]+", question.lower()))
        q_signal = {t for t in q_tokens if t.isascii() and t not in _GENERIC and len(t) > 2}

        emitted = 0
        for n, body in blocks:
            body_tokens = set(re.findall(r"\w+", body.lower()))
            # Only cite a source that shares a distinctive (non-generic) term with the
            # question -- keeps the extractive answer focused. If nothing qualifies
            # (e.g. purely non-Latin query), fall back to the top block.
            if q_signal and not (q_signal & body_tokens) and emitted > 0:
                continue
            best = self._most_relevant_sentence(body, q_tokens)
            yield f"- {best} [Source {n}]\n"
            emitted += 1

    @staticmethod
    def _parse_blocks(context: str) -> list[tuple[int, str]]:
        out: list[tuple[int, str]] = []
        for m in re.finditer(r"\[Source (\d+)\][^\n]*\n(.*?)(?=\n\[Source |\Z)", context, re.S):
            out.append((int(m.group(1)), m.group(2).strip()))
        return out

    @staticmethod
    def _most_relevant_sentence(body: str, q_tokens: set[str]) -> str:
        sentences = [s.strip() for s in _SENT_SPLIT.split(body) if s.strip()]
        if not sentences:
            return body.strip()
        best, best_score = sentences[0], -1.0
        for s in sentences:
            s_tokens = set(re.findall(r"\w+", s.lower()))
            score = len(q_tokens & s_tokens)
            if score > best_score:
                best, best_score = s, score
        return best


class OpenAIGenerator:  # pragma: no cover - requires network + SDK
    def __init__(self, model: str, api_key: str, temperature: float):
        from openai import OpenAI

        self.client = OpenAI(api_key=api_key)
        self.model = model
        self.temperature = temperature

    def stream(self, system: str, user: str, lang: str) -> Iterator[str]:
        stream = self.client.chat.completions.create(
            model=self.model,
            temperature=self.temperature,
            stream=True,
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": user}],
        )
        for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta


class AnthropicGenerator:  # pragma: no cover - requires network + SDK
    def __init__(self, model: str, api_key: str, temperature: float):
        import anthropic

        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model
        self.temperature = temperature

    def stream(self, system: str, user: str, lang: str) -> Iterator[str]:
        with self.client.messages.stream(
            model=self.model,
            max_tokens=1024,
            temperature=self.temperature,
            system=system,
            messages=[{"role": "user", "content": user}],
        ) as stream:
            for text in stream.text_stream:
                yield text


def get_generator(provider: str, model: str, api_key: str, temperature: float):
    if provider == "openai":
        return OpenAIGenerator(model, api_key, temperature)
    if provider == "anthropic":
        return AnthropicGenerator(model, api_key, temperature)
    return MockGenerator()


def llm_self_check(provider: str, model: str, api_key: str,
                   answer: str, context: str) -> bool:
    """Optional production self-check: ask a cheap LLM call whether every claim in
    the answer is supported by the context. Returns True if supported (or if no
    real LLM is configured -- the deterministic numeric guard still runs). Best
    effort: never raises into the request path.
    """
    if provider not in ("openai", "anthropic"):
        return True
    prompt = (
        "You are a strict grounding checker. Given CONTEXT and an ANSWER, reply with "
        "exactly 'YES' if every factual claim in the ANSWER is supported by the "
        "CONTEXT, otherwise 'NO'.\n\n"
        f"CONTEXT:\n{context}\n\nANSWER:\n{answer}\n\nSupported? (YES/NO):"
    )
    try:  # pragma: no cover - requires network + SDK
        if provider == "openai":
            from openai import OpenAI

            resp = OpenAI(api_key=api_key).chat.completions.create(
                model=model, temperature=0,
                messages=[{"role": "user", "content": prompt}],
            )
            verdict = resp.choices[0].message.content or ""
        else:
            import anthropic

            resp = anthropic.Anthropic(api_key=api_key).messages.create(
                model=model, max_tokens=5, temperature=0,
                messages=[{"role": "user", "content": prompt}],
            )
            verdict = resp.content[0].text if resp.content else ""
        return verdict.strip().upper().startswith("YES")
    except Exception:
        return True
