# tests/eval_handwriting.py : Phase 4.2 handwriting OCR word-accuracy evaluation

import difflib
import json
import re
import sys
from pathlib import Path

from knowledge.ingest import clean

GT_PATH = Path(__file__).parent / "handwriting_ground_truth.json"


def _normalize_words(text):
    cleaned = clean(text or "")
    cleaned = re.sub(r"date:\s*_+", "date:", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"page\s+no\.?", "", cleaned, flags=re.IGNORECASE)
    # Strip pure bullet/punctuation tokens so formatting symbols don't skew word accuracy
    tokens = [re.sub(r"^[^\w]+|[^\w]+$", "", w.lower()) for w in cleaned.split()]
    return [t for t in tokens if t]


def word_accuracy(reference_text, hypothesis_text):
    """Compute word-level accuracy (matched words / max(len(ref), len(hyp))) in percent."""
    ref_words = _normalize_words(reference_text)
    hyp_words = _normalize_words(hypothesis_text)
    if not ref_words and not hyp_words:
        return 100.0, 0, 0
    matcher = difflib.SequenceMatcher(None, ref_words, hyp_words)
    matched = sum(block.size for block in matcher.get_matching_blocks())
    denom = max(len(ref_words), len(hyp_words))
    return round((matched / denom) * 100, 1), matched, len(ref_words)


def evaluate_handwriting(gt_path=GT_PATH, live=False):
    """Evaluate handwriting accuracy on sample pages (using saved OCR files or live OCR)."""
    entries = json.loads(Path(gt_path).read_text(encoding="utf-8"))
    results = []
    total_matched = 0
    total_ref_words = 0

    for item in entries:
        if live:
            from knowledge.ocr import read_handwriting
            res = read_handwriting(item["image"])
            if res["error"]:
                hyp_text = ""
                err = res["error"]
            else:
                hyp_text = res["text"]
                err = None
        else:
            hyp_text = Path(item["ocr_file"]).read_text(encoding="utf-8")
            err = None

        acc, matched, ref_count = word_accuracy(item["ground_truth"], hyp_text)
        total_matched += matched
        total_ref_words += ref_count
        results.append({
            "image": item["image"],
            "accuracy": acc,
            "matched_words": matched,
            "reference_words": ref_count,
            "error": err,
        })

    overall = round((total_matched / total_ref_words) * 100, 1) if total_ref_words else 0.0
    return {"pages": results, "overall_accuracy": overall}


if __name__ == "__main__":
    live_mode = "--live" in sys.argv
    summary = evaluate_handwriting(live=live_mode)
    mode_label = "live OCR" if live_mode else "saved OCR transcripts"
    print(f"Handwriting Accuracy Evaluation ({len(summary['pages'])} pages, {mode_label})")
    for p in summary["pages"]:
        extra = f" | ERROR: {p['error']}" if p["error"] else ""
        print(f"  {p['image']}: {p['accuracy']}% ({p['matched_words']}/{p['reference_words']} words){extra}")
    print(f"Overall word accuracy: {summary['overall_accuracy']}%")
