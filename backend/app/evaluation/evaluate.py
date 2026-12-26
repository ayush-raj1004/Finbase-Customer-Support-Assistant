"""Run the evaluation and print real numbers. From the backend folder:

    python -m app.evaluation.evaluate              # retrieval, configs and answers
    python -m app.evaluation.evaluate --llm        # answers through Gemini (needs GEMINI_API_KEY)
"""
import argparse
import json
import tempfile
import time
from pathlib import Path

from app.config import get_settings
from app.services.embeddings import Embedder
from app.services.llm_service import GeminiLLM, unsupported_numbers
from app.services.rag_pipeline import RagPipeline
from app.services.retriever import Retriever
from app.services.vector_store import VectorStore
from scripts.ingest_documents import ingest

HERE = Path(__file__).parent


def load(name: str) -> list[dict]:
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def is_relevant(source: str, text: str, case: dict) -> bool:
    flat = " ".join(text.split()).lower()
    return source == case["expected_source"] and any(e.strip().lower() in flat for e in case["evidence"])


def retrieval_metrics(retriever: Retriever, cases: list[dict], k: int) -> dict:
    precision, recall, hit, reciprocal = [], [], [], []
    for case in (c for c in cases if c["answerable"]):
        total = sum(is_relevant(r["metadata"]["source"], r["text"], case) for r in retriever.records.values())
        if total == 0:
            raise ValueError(f"{case['id']}: evidence not found in any chunk")
        flags = [is_relevant(h.metadata["source"], h.text, case) for h in retriever.search(case["question"], k)]
        precision.append(sum(flags) / k)
        recall.append(sum(flags) / total)
        hit.append(any(flags))
        reciprocal.append(next((1 / rank for rank, flag in enumerate(flags, 1) if flag), 0))
    n = len(hit)
    return {"questions": n, f"precision@{k}": sum(precision) / n, f"recall@{k}": sum(recall) / n,
            "hit_rate": sum(hit) / n, "mrr": sum(reciprocal) / n}


def answer_metrics(pipeline: RagPipeline, cases: list[dict], pause: float) -> dict:
    rows = []
    for case in cases:
        started = time.perf_counter()
        result = pipeline.answer(case["question"], case["id"])
        ms = (time.perf_counter() - started) * 1000
        answered = result["status"] == "answered"
        found = [m for m in case["must_include"] if m.lower() in result["answer"].lower()]
        complete = len(found) / len(case["must_include"]) if case["must_include"] else None
        cited_ok = any(s["document"] == case.get("expected_source") for s in result["sources"])
        grounded = not (answered and unsupported_numbers(
            result["answer"], result["standalone_question"], [s["snippet"] for s in result["sources"]]))
        correct = (answered and complete == 1 and cited_ok) if case["answerable"] else not answered
        rows.append({"id": case["id"], "answerable": case["answerable"], "answered": answered, "correct": correct,
                     "completeness": complete, "citation_ok": cited_ok, "grounded": grounded, "ms": ms,
                     "mode": result["mode"], "missing": [m for m in case["must_include"] if m not in found]})
        time.sleep(pause)
    yes = [r for r in rows if r["answerable"]]
    no = [r for r in rows if not r["answerable"]]
    answered = [r for r in rows if r["answered"]]
    return {
        "answer_correct": f"{sum(r['correct'] for r in yes)}/{len(yes)}",
        "completeness": round(sum(r["completeness"] for r in yes) / len(yes), 3),
        "right_document_cited": f"{sum(r['citation_ok'] for r in yes)}/{len(yes)}",
        "unsupported_refused": f"{sum(r['correct'] for r in no)}/{len(no)}",
        "false_refusals": sum(not r["answered"] for r in yes),
        "answers_with_unsupported_numbers": f"{sum(not r['grounded'] for r in answered)}/{len(answered)}",
        "modes": sorted({r["mode"] for r in rows}),
        "avg_ms": round(sum(r["ms"] for r in rows) / len(rows)),
        "failures": [r for r in rows if not r["correct"]],
    }


def followup_metrics(pipeline: RagPipeline, pause: float) -> str:
    cases = load("followup_questions.json")
    passed = 0
    for n, case in enumerate(cases):
        for turn in case["turns"]:
            result = pipeline.answer(turn, f"followup-{n}")
            time.sleep(pause)
        passed += all(m.lower() in result["answer"].lower() for m in case["must_include"])
    return f"{passed}/{len(cases)}"


def show(title: str, rows: list[dict]) -> None:
    print(f"\n{title}")
    keys = list(rows[0])
    print("| " + " | ".join(keys) + " |\n|" + "---|" * len(keys))
    for row in rows:
        print("| " + " | ".join(f"{v:.3f}" if isinstance(v, float) else str(v) for v in row.values()) + " |")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--llm", action="store_true", help="evaluate Gemini answers (uses API quota)")
    args = parser.parse_args()
    settings = get_settings()
    embedder = Embedder(settings.model_dir)
    ingest(settings, embedder)
    store = VectorStore(settings.vector_dir)
    dev, holdout = load("test_questions.json"), load("holdout_questions.json")

    def make(store=store, **options) -> Retriever:
        return Retriever(store, embedder, settings.top_k, settings.min_similarity, **options)

    if not args.llm:
        variants = {"vectors only": dict(use_bm25=False, use_boosts=False),
                    "BM25 only": dict(use_vectors=False, use_boosts=False),
                    "hybrid": dict(use_boosts=False), "hybrid + boosts (default)": {}}
        show("Retrieval method (development set, K=5)",
             [{"config": n, **retrieval_metrics(make(**o), dev, 5)} for n, o in variants.items()])
        show("Top-K (development set)", [
            {"K": k, **{key.split("@")[0]: v for key, v in retrieval_metrics(make(), dev, k).items()}}
            for k in (3, 5, 8)])
        rows = []
        for size in (500, 800, 1200):
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
                trial = get_settings()
                trial.vector_dir, trial.max_chunk_chars = Path(folder), size
                ingest(trial, embedder)
                retriever = make(VectorStore(trial.vector_dir))
                rows.append({"max_chars": size, "chunks": len(retriever.records),
                             **retrieval_metrics(retriever, dev, 5)})
        show("Chunk size (development set)", rows)
        show("Held-out set", [{"set": "holdout", **retrieval_metrics(make(), holdout, 5)}])

    llm, pause = None, 0.0
    if args.llm:
        if not settings.gemini_api_key:
            raise SystemExit("Set GEMINI_API_KEY in backend/.env first")
        llm = GeminiLLM(settings.gemini_api_key, settings.gemini_model, settings.llm_timeout_s)
        pause = 7.0                                    # stay under free-tier rate limits
    for name, cases in (("development", dev), ("held-out", holdout)):
        metrics = answer_metrics(RagPipeline(make(), llm), cases, pause)
        print(f"\nAnswers, {name} set")
        print(json.dumps(metrics, ensure_ascii=False, indent=1))
    print("\nFollow-up conversations passed:", followup_metrics(RagPipeline(make(), llm), pause))


if __name__ == "__main__":
    main()
