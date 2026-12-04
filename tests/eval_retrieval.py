# tests/eval_retrieval.py : Phase 4.2 retrieval hit-rate evaluation (20 test questions)

import json
from pathlib import Path

from config import TOP_K
from knowledge.retrieve import retrieve

QUESTIONS_PATH = Path(__file__).parent / "retrieval_questions.json"


def evaluate_retrieval(questions_path=QUESTIONS_PATH, k=TOP_K):
    """Run retrieve(question, k=k) on every test question and return hit-rate summary."""
    questions = json.loads(Path(questions_path).read_text(encoding="utf-8"))
    results = []
    top1_hits = 0
    topk_hits = 0

    for item in questions:
        hits = retrieve(item["question"], k=k)
        expected = (item["expected_source"], item["expected_page"])
        returned = [(c["source"], c["page"]) for c in hits]
        in_topk = expected in returned
        is_top1 = bool(returned) and returned[0] == expected
        if is_top1:
            top1_hits += 1
        if in_topk:
            topk_hits += 1
        results.append({
            "id": item["id"],
            "question": item["question"],
            "expected": expected,
            "returned": returned,
            "top1_hit": is_top1,
            "topk_hit": in_topk,
        })

    total = len(questions)
    return {
        "total": total,
        "k": k,
        "top1_hits": top1_hits,
        "top1_rate": round((top1_hits / total) * 100, 1) if total else 0.0,
        "topk_hits": topk_hits,
        "topk_rate": round((topk_hits / total) * 100, 1) if total else 0.0,
        "details": results,
    }


if __name__ == "__main__":
    summary = evaluate_retrieval()
    print(f"Retrieval Evaluation ({summary['total']} questions, k={summary['k']})")
    print(f"Top-1 hit rate : {summary['top1_hits']}/{summary['total']} ({summary['top1_rate']}%)")
    print(f"Top-{summary['k']} hit rate : {summary['topk_hits']}/{summary['total']} ({summary['topk_rate']}%)")
    print("\nPer-question breakdown:")
    for r in summary["details"]:
        status = "HIT " if r["topk_hit"] else "MISS"
        rank = "top-1" if r["top1_hit"] else ("top-k" if r["topk_hit"] else "none ")
        print(f"  [{status} | {rank}] {r['id']}: expected {r['expected']} | got {r['returned'][:2]}")
