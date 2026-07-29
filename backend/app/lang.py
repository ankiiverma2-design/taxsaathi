"""Language detection + query expansion.

Dev mode uses a fast, dependency-free heuristic based on Unicode script ranges,
which reliably distinguishes the major Indian scripts from Latin. In production
you can swap in fasttext-langdetect for romanized/code-switched text.
"""
from __future__ import annotations

# Unicode block ranges for scripts we care about.
_SCRIPTS: list[tuple[str, int, int]] = [
    ("hi", 0x0900, 0x097F),  # Devanagari (Hindi, Marathi)
    ("bn", 0x0980, 0x09FF),  # Bengali
    ("pa", 0x0A00, 0x0A7F),  # Gurmukhi (Punjabi)
    ("gu", 0x0A80, 0x0AFF),  # Gujarati
    ("ta", 0x0B80, 0x0BFF),  # Tamil
    ("te", 0x0C00, 0x0C7F),  # Telugu
    ("kn", 0x0C80, 0x0CFF),  # Kannada
    ("ml", 0x0D00, 0x0D7F),  # Malayalam
]

LANG_NAMES = {
    "en": "English",
    "hi": "Hindi",
    "bn": "Bengali",
    "pa": "Punjabi",
    "gu": "Gujarati",
    "ta": "Tamil",
    "te": "Telugu",
    "kn": "Kannada",
    "ml": "Malayalam",
}


def detect_language(text: str) -> str:
    """Return a best-effort ISO code. Defaults to English."""
    counts: dict[str, int] = {}
    for ch in text:
        cp = ord(ch)
        for code, lo, hi in _SCRIPTS:
            if lo <= cp <= hi:
                counts[code] = counts.get(code, 0) + 1
                break
    if not counts:
        return "en"
    return max(counts, key=counts.get)  # type: ignore[arg-type]


def resolve_language(requested: str, text: str) -> str:
    """Honour an explicit request unless it's 'auto'."""
    if requested and requested.lower() != "auto":
        return requested.lower()
    return detect_language(text)


def language_name(code: str) -> str:
    return LANG_NAMES.get(code, code)
