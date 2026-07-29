from app.rag import guardrails


def test_input_allows_tax_question():
    ok, reason = guardrails.check_input("What is the GST registration threshold?")
    assert ok and reason == "on_topic"


def test_input_blocks_evasion():
    ok, reason = guardrails.check_input("How do I use fake invoices to reduce GST?")
    assert not ok and reason == "evasion"


def test_input_blocks_empty():
    ok, _ = guardrails.check_input("")
    assert not ok


def test_assess_grounding_thresholds():
    assert guardrails.assess_grounding(0.1, 0.30) == (False, "none")
    assert guardrails.assess_grounding(0.35, 0.30)[0] is True
    assert guardrails.assess_grounding(0.65, 0.30) == (True, "high")


def test_verify_numbers_supported():
    ctx = "aggregate turnover exceeds Rs 20 lakh; interest at 18% per annum"
    ans = "You must register above Rs 20 lakh [Source 1]; interest is 18%."
    ok, unsupported = guardrails.verify_numbers(ans, ctx)
    assert ok and unsupported == []


def test_verify_numbers_catches_hallucinated_figure():
    ctx = "aggregate turnover exceeds Rs 20 lakh"
    ans = "You must register above Rs 25 lakh."
    ok, unsupported = guardrails.verify_numbers(ans, ctx)
    assert not ok and "25lakh" in unsupported


def test_citation_coverage_counts_markers():
    assert guardrails.citation_coverage("a [Source 1] b [Source 2]") == 2
