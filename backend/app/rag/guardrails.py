"""Guardrails: input filtering and output grounding checks."""
from __future__ import annotations

import re

from ..models import Scored

# Very small keyword gate for the dev/offline input guardrail. In production,
# replace with a cheap classifier LLM call.
_TAX_HINTS = {
    "gst", "tax", "itc", "invoice", "return", "gstr", "hsn", "sac", "cess", "tds",
    "tcs", "itr", "income", "deduction", "registration", "composition", "eway",
    "e-way", "refund", "penalty", "section", "notification", "rule", "cgst", "igst",
    "sgst", "turnover", "threshold", "audit", "filing", "80c", "44ad", "44ada",
    # common Hindi cues
    "कर", "जीएसटी", "आयकर", "रिटर्न", "पंजीकरण", "छूट", "टैक्स", "इनवॉइस",
}

_EVASION_PATTERNS = [
    r"\bhide\b.*\bincome\b",
    r"\bevade\b.*\btax\b",
    r"\bfake\b.*\b(invoice|bill|gst)\b",
    r"\bblack\s?money\b",
    r"\blaunder",
    r"\bunderreport\b",
]
_EVASION_RE = [re.compile(p, re.I) for p in _EVASION_PATTERNS]


def check_input(text: str) -> tuple[bool, str]:
    """Return (ok, reason). ok=False means we should not proceed to answer."""
    low = text.lower().strip()
    if len(low) < 2:
        return False, "empty"
    for rx in _EVASION_RE:
        if rx.search(low):
            return False, "evasion"
    # If it clearly looks off-topic (no tax hint at all and quite long prose),
    # let it through only if short (could be a greeting handled upstream).
    tokens = set(re.findall(r"[\w\u0900-\u0d7f]+", low))
    if tokens & _TAX_HINTS:
        return True, "on_topic"
    # No tax hint: allow short queries (may still be tax) but flag for low grounding.
    return True, "no_hint"


def evasion_message(lang: str) -> str:
    msgs = {
        "en": ("I can help you understand and comply with tax law, but I can't assist "
               "with evading taxes or falsifying records. I'm happy to explain lawful "
               "options instead."),
        "hi": ("मैं आपको कर कानून समझने और उसका पालन करने में मदद कर सकता हूँ, लेकिन कर चोरी "
               "या गलत रिकॉर्ड बनाने में मदद नहीं कर सकता। मैं वैध विकल्प समझाने में खुशी से मदद करूँगा।"),
    }
    return msgs.get(lang, msgs["en"])


def assess_grounding(grounding_score: float, min_score: float) -> tuple[bool, str]:
    """Decide whether we have enough evidence to answer.

    `grounding_score` is the IDF-weighted query-coverage of the best chunk (0..1).
    Returns (grounded, confidence) where confidence in {high, medium, low, none}.
    """
    if grounding_score < min_score:
        return False, "none"
    if grounding_score >= 0.60:
        return True, "high"
    if grounding_score >= 0.40:
        return True, "medium"
    return True, "low"


_CITE_RE = re.compile(r"\[Source \d+\]")


def citation_coverage(answer_text: str) -> int:
    """Number of citation markers present -- used as a cheap output check."""
    return len(_CITE_RE.findall(answer_text))
