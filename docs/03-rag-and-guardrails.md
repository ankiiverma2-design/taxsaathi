# 03 — RAG & Guardrails (anti-hallucination)

> The single biggest risk in a tax bot is a **confident wrong answer**. This doc is the defense.

---

## 1. Retrieval: hybrid is non-negotiable

Use **both** dense and sparse retrieval, then fuse:

- **Dense (semantic):** embeddings (`bge-m3`) catch conceptual/paraphrased questions and
  multilingual queries ("मुझे ITC कब नहीं मिलेगा?" ≈ "when is input tax credit blocked?").
- **Sparse (BM25/keyword):** essential for exact tokens — `44AD`, `GSTR-3B`, `12/2017`, HSN
  codes, form names. Embeddings alone routinely miss these.
- **Fusion:** Reciprocal Rank Fusion (RRF) to merge the two ranked lists.

**Metadata pre-filtering:** when the query implies a time period or tax type, filter first
(e.g. `law = "CGST Act 2017"`, `superseded = false`).

**Query expansion:** for non-English queries, generate an English "retrieval query" in addition
to the original so we hit the English corpus well.

---

## 2. Reranking (cheapest big accuracy win)

Retrieve ~20 candidates, then rerank with a cross-encoder (`bge-reranker-v2-m3` or Cohere Rerank)
and keep the top **5–6**. This filters near-misses and directly reduces hallucination because the
LLM only sees highly relevant context.

---

## 3. The generation prompt (strict grounding)

System prompt skeleton:

```
You are TaxSaathi, an assistant that explains Indian tax law (GST & Income Tax) to
small business owners and junior accountants.

RULES:
1. Answer ONLY using the CONTEXT provided below. Do not use prior knowledge.
2. Cite every factual claim with [Source N] matching the context blocks.
3. If the CONTEXT does not contain enough to answer, reply exactly:
   "मुझे यह जानकारी उपलब्ध कानूनी टेक्स्ट में स्पष्ट रूप से नहीं मिली। कृपया किसी CA से सलाह लें।"
   (or the equivalent in the user's language). Do NOT guess.
4. Answer in the user's language: {user_language}. Keep legal terms, section numbers,
   and citations in English.
5. Be concrete and practical. Use a short example when helpful.
6. Never state a filing deadline, rate, or penalty amount unless it appears in CONTEXT.
7. End with: "यह जानकारी केवल सामान्य मार्गदर्शन के लिए है, यह CA की सलाह का विकल्प नहीं है।"

CONTEXT:
[Source 1] (CGST Act 2017, Section 16(2)) …text…
[Source 2] (Notification 12/2017, 28-Jun-2017) …text…
...

USER QUESTION: {question}
```

Keep temperature low (0–0.2). Stream the output.

---

## 4. Output guardrail (post-generation checks)

Before showing an answer, run cheap checks:

1. **Citation coverage:** does the answer actually reference `[Source N]`? If it makes claims
   with zero citations → downgrade to the "not found" response.
2. **Grounding check (optional, higher accuracy):** a second small LLM call asks "Is every claim
   in this answer supported by the context? yes/no + which claim isn't." If no → regenerate or
   fall back.
3. **Numeric/deadline guard:** regex out rates, dates, amounts, percentages in the answer and
   confirm each appears in the retrieved context. Numbers are where hallucination hurts most.
4. **Disclaimer appended** every time.

---

## 5. Handling "I don't know" gracefully

A bot that admits ignorance is *more* trustworthy, not less. When coverage is low:
- Say the law text on this wasn't found.
- Offer the closest thing you *did* find ("I found rules on X, but not your specific Y").
- Suggest consulting a CA, and (Phase 2) offer to notify when the corpus is updated.

---

## 6. Multilingual specifics

- **Detect** query language; **answer** in it.
- **Retrieve** against English (authoritative) corpus using an English query expansion.
- **Always show the English citation snippet** — legal meaning lives in the English text; the
  translated answer is a convenience layer.
- Test with real code-switched queries (Hinglish: "GST registration ka threshold kya hai?").
- Pick an LLM that's genuinely strong in Indian languages — test **GPT-4o**, **Claude**, and
  Indian-native models (**Sarvam**, **Krutrim**) on your own eval set before committing.

---

## 7. Evaluation harness (you can't be "bulletproof" without this)

Create `eval/goldset.jsonl` — 50–100 real questions with:
- the question (in multiple languages),
- the correct answer key points,
- the expected source(s) (section/notification).

Measure on every change to prompt/chunking/model:
- **Retrieval hit rate:** was the correct source in the retrieved set? (top-k recall)
- **Citation accuracy:** did the answer cite the right source?
- **Groundedness:** % of claims supported by context (LLM-as-judge + spot manual review).
- **Refusal correctness:** does it correctly refuse when the answer isn't in the corpus?
  (include deliberately-unanswerable questions in the goldset).
- **Language quality:** native-speaker spot check for Hindi/regional answers.

Gate deploys on these. No metric regressions ship.

---

## 8. Safety & liability guardrails

- Refuse illegal tax **evasion** help; allow legitimate tax **planning** questions.
- Never present output as certified/final advice.
- Log everything (query, sources, model, feedback) for audit + eval.
- Keep the disclaimer visible in the UI *and* in each answer.
