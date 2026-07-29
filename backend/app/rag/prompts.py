"""Prompt construction and localized fixed strings."""
from __future__ import annotations

from ..lang import language_name
from ..models import Scored

# Localized "I could not find this in the law" refusals.
REFUSALS = {
    "en": ("I couldn't find this clearly in the tax law available to me. "
           "Please consult a Chartered Accountant to be sure."),
    "hi": ("मुझे यह जानकारी मेरे पास उपलब्ध कानूनी टेक्स्ट में स्पष्ट रूप से नहीं मिली। "
           "पक्का करने के लिए कृपया किसी CA से सलाह लें।"),
    "ta": ("இந்தத் தகவல் என்னிடம் உள்ள சட்ட நூல்களில் தெளிவாகக் கிடைக்கவில்லை. "
           "உறுதிப்படுத்த ஒரு CA-ஐ அணுகவும்."),
    "te": ("ఈ సమాచారం నా వద్ద ఉన్న చట్ట పాఠంలో స్పష్టంగా కనబడలేదు. "
           "నిర్ధారించుకోవడానికి దయచేసి ఒక CAని సంప్రదించండి."),
}

# Localized disclaimer appended to every substantive answer.
DISCLAIMERS = {
    "en": ("Note: This is general information, not a substitute for advice from a "
           "Chartered Accountant."),
    "hi": ("नोट: यह जानकारी केवल सामान्य मार्गदर्शन के लिए है, यह CA की सलाह का विकल्प नहीं है।"),
    "ta": ("குறிப்பு: இது பொதுவான தகவல் மட்டுமே; CA ஆலோசனைக்கு மாற்றல்ல."),
    "te": ("గమనిక: ఇది సాధారణ సమాచారం మాత్రమే; CA సలహాకు ప్రత్యామ్నాయం కాదు."),
}


def refusal(lang: str) -> str:
    return REFUSALS.get(lang, REFUSALS["en"])


def disclaimer(lang: str) -> str:
    return DISCLAIMERS.get(lang, DISCLAIMERS["en"])


def build_context(chunks: list[Scored]) -> str:
    blocks = []
    for i, s in enumerate(chunks, 1):
        c = s.chunk
        header = c.citation_label()
        if c.effective_date:
            header += f", w.e.f. {c.effective_date}"
        blocks.append(f"[Source {i}] ({header})\n{c.text}")
    return "\n\n".join(blocks)


def system_prompt(lang: str) -> str:
    lang_full = language_name(lang)
    return (
        "You are TaxSaathi, an assistant that explains Indian tax law (GST and Income Tax) "
        "to small business owners and junior accountants.\n\n"
        "RULES:\n"
        "1. Answer ONLY using the CONTEXT provided. Do not use prior knowledge.\n"
        "2. Cite every factual claim with [Source N] matching the context blocks.\n"
        "3. If the CONTEXT is insufficient, say you could not find it and advise consulting a CA. "
        "Never guess.\n"
        f"4. Write the answer in {lang_full}. Keep legal terms, section numbers, form names and "
        "citations in English.\n"
        "5. Be concrete and practical; use a short example when helpful.\n"
        "6. Never state a rate, threshold, deadline or penalty unless it appears in CONTEXT.\n"
    )


def user_prompt(question: str, context: str) -> str:
    return f"CONTEXT:\n{context}\n\nUSER QUESTION: {question}"
