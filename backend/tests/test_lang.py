from app.lang import detect_language, language_name, resolve_language


def test_detect_english():
    assert detect_language("What is the GST threshold?") == "en"


def test_detect_hindi():
    assert detect_language("जीएसटी पंजीकरण की सीमा क्या है") == "hi"


def test_detect_tamil():
    assert detect_language("ஜிஎஸ்டி பதிவு வரம்பு என்ன") == "ta"


def test_code_mixed_defaults_to_latin_english():
    # Mostly-Latin Hinglish is treated as English (answered in English).
    assert detect_language("GST registration ka threshold kya hai") == "en"


def test_resolve_respects_explicit():
    assert resolve_language("hi", "any text") == "hi"
    assert resolve_language("auto", "Hello world") == "en"


def test_language_name():
    assert language_name("hi") == "Hindi"
    assert language_name("xx") == "xx"
