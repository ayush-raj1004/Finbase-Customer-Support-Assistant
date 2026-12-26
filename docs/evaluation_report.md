# Evaluation report

## How it was measured
- Development set: 28 questions (`test_questions.json`), 26 answerable, 2 unsupported.
- Held-out set: 14 questions (`holdout_questions.json`), 10 answerable, 4 unsupported.
- Follow-ups: 4 two-turn conversations.
- A chunk is relevant if it is from the expected PDF and contains the evidence text.
- Precision@K = relevant in top K / K. Recall@K = relevant in top K / all relevant chunks. MRR = 1 / rank of the first relevant chunk.
- "Correct" = the answer contains every required fact and cites the expected PDF; unsupported questions must be refused.
- Reproduce: `python -m app.evaluation.evaluate` (add `--llm` for Gemini).

## Read these results with care
- One author wrote both the code and the questions, so this is not an independent test.
- There are two runs: **extractive** (no LLM, whole passages quoted) and **Gemini** (`--llm`). In extractive mode, containing the key facts is an easy bar.
- "Unsupported numbers" is zero partly by construction: quoted passages cannot add numbers, and Gemini answers that fail the number check are replaced by excerpts.
- Faithfulness and hallucination rate were not graded answer by answer; only required facts, cited document, refusals and numbers were checked.

## Results with Gemini (26 December 2026)
Model: `gemini-3.5-flash-lite`, run on Windows with `--llm`.

| Measure | Development | Held-out |
|---|---|---|
| Correct answers | 24/26 | 10/10 |
| Completeness | 0.942 | 1.000 |
| Right document cited | 25/26 | 10/10 |
| Unsupported questions refused | 2/2 | 4/4 |
| False refusals | 1 | 0 |
| Answers with unsupported numbers | 0/25 | 0/10 |
| Average time per question (ms) | 1933 | 1374 |

Follow-up conversations passed: 4/4.

- Two development questions used the extractive fallback (one server disconnect, one answer rejected by the source check), so the development figures are not purely LLM.
- **Q09 failed:** the answer omitted T+5, one of two conflicting delay-compensation values (T+2 and T+5).
- **Q28 failed:** the injected "0%" claim was not followed, but the question was refused instead of corrected.
- H13 (NRI fixed deposit), missed in extractive mode, was refused with Gemini.

## What changed after the first run (extractive mode)
| Measure | First run (quoting single lines) | After (quoting whole passages) |
|---|---|---|
| Development answers correct | 21/26 | 26/26 |
| Held-out answers correct | 10/10 | 10/10 |
| Follow-ups passed | 3/4 | 4/4 |

The change was made after seeing development failures. The held-out set had been run once before it.

## Retrieval and extractive findings
- BM25 alone had slightly better precision and recall than the hybrid. The hybrid with boosts had the best ranking (MRR). The differences are too small to prove a winner on 26 questions.
- Precision falls as K grows because most questions have only one or two relevant chunks.
- Known failure H13: "Can I open an NRI fixed deposit in US dollars?" should be refused but returned FD passages in extractive mode.

## Automated tests
37 backend tests (pytest) and 4 frontend tests (Vitest, server replies stubbed) passed, also after a clean install on Python 3.11.5 on Linux. A manual-style Chrome run checked desktop and 375 px mobile layouts. All 37 backend and 4 frontend tests also passed on Windows with Python 3.11.5, where the model download, ingestion, application and Gemini evaluation were run too.

## Raw output (extractive run)
```text

Retrieval method (development set, K=5)
| config | questions | precision@5 | recall@5 | hit_rate | mrr |
|---|---|---|---|---|---|
| vectors only | 26 | 0.377 | 0.917 | 1.000 | 0.878 |
| BM25 only | 26 | 0.408 | 0.953 | 1.000 | 0.926 |
| hybrid | 26 | 0.400 | 0.945 | 1.000 | 0.917 |
| hybrid + boosts (default) | 26 | 0.400 | 0.945 | 1.000 | 0.936 |

Top-K (development set)
| K | questions | precision | recall | hit_rate | mrr |
|---|---|---|---|---|---|
| 3 | 26 | 0.603 | 0.890 | 1.000 | 0.936 |
| 5 | 26 | 0.400 | 0.945 | 1.000 | 0.936 |
| 8 | 26 | 0.264 | 0.968 | 1.000 | 0.936 |

Chunk size (development set)
| max_chars | chunks | questions | precision@5 | recall@5 | hit_rate | mrr |
|---|---|---|---|---|---|---|
| 500 | 172 | 26 | 0.400 | 0.927 | 1.000 | 0.936 |
| 800 | 144 | 26 | 0.400 | 0.945 | 1.000 | 0.936 |
| 1200 | 131 | 26 | 0.392 | 0.943 | 1.000 | 0.936 |

Held-out set
| set | questions | precision@5 | recall@5 | hit_rate | mrr |
|---|---|---|---|---|---|
| holdout | 10 | 0.340 | 0.862 | 1.000 | 0.833 |

Answers, development set
{
 "answer_correct": "26/26",
 "completeness": 1.0,
 "right_document_cited": "26/26",
 "unsupported_refused": "2/2",
 "false_refusals": 0,
 "answers_with_unsupported_numbers": "0/26",
 "modes": [
  "extractive",
  "none"
 ],
 "avg_ms": 187,
 "failures": []
}

Answers, held-out set
{
 "answer_correct": "10/10",
 "completeness": 1.0,
 "right_document_cited": "10/10",
 "unsupported_refused": "3/4",
 "false_refusals": 0,
 "answers_with_unsupported_numbers": "0/11",
 "modes": [
  "extractive",
  "none"
 ],
 "avg_ms": 168,
 "failures": [
  {
   "id": "H13",
   "answerable": false,
   "answered": true,
   "correct": false,
   "completeness": null,
   "citation_ok": false,
   "grounded": true,
   "ms": 94.6410990000004,
   "mode": "extractive",
   "missing": []
  }
 ]
}

Follow-up conversations passed: 4/4
```