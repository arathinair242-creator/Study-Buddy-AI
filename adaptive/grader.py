"""Answer grading (Step 4) using GRADER_MODEL at temperature 0, with plain-code MCQ grading."""

from __future__ import annotations

import json
import re
from typing import Any, Optional

import config
from adaptive import llm

VALID_MISTAKE_TYPES = {"careless_slip", "misconception", "missing_prerequisite"}


def _parse_json_safe(raw_text: str) -> Optional[dict[str, Any]]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if not match:
            return None
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return None


def _clamp_score(value: Any) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        num = 0.0
    return round(max(0.0, min(1.0, num)), 4)


def grade_answer(
    question: str,
    correct_answer: str,
    student_answer: str,
    rubric: str = "",
    *,
    qtype: str = "short",
    session_id: str = "",
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    """Grade a student's answer. Returns {correct, score, mistake_type, feedback}."""
    cleaned_student = (student_answer or "").strip()
    if not cleaned_student:
        return {
            "correct": False,
            "score": 0.0,
            "mistake_type": None,
            "feedback": "No answer given",
        }

    # For MCQ, grade in plain code and skip the AI to save cost
    if qtype.strip().lower() == "mcq":
        is_match = cleaned_student.lower() == (correct_answer or "").strip().lower()
        return {
            "correct": is_match,
            "score": 1.0 if is_match else 0.0,
            "mistake_type": None if is_match else "misconception",
            "feedback": "Correct!" if is_match else f"Incorrect. Expected: {correct_answer}",
        }

    prompt = (
        "Return ONLY JSON with keys: correct, score, mistake_type, feedback.\n"
        f"Question: {question}\n"
        f"Correct Answer: {correct_answer}\n"
        f"Student Answer: {cleaned_student}\n"
        f"Rubric: {rubric or 'Award >= 0.6 if core idea is accurate; otherwise < 0.6.'}\n\n"
        "Rules:\n"
        "- score: number from 0 to 1\n"
        "- correct: true if score >= 0.6 else false\n"
        "- mistake_type: one of careless_slip, misconception, missing_prerequisite, or null when correct\n"
        "- feedback: short 1-2 sentence explanation\n"
    )

    try:
        raw = llm.call_llm(
            prompt,
            model=config.GRADER_MODEL,
            temperature=config.GRADER_TEMPERATURE,
            session_id=session_id,
            db_path=db_path,
        )
    except llm.LLMError as exc:
        return {
            "correct": False,
            "score": 0.0,
            "mistake_type": "misconception",
            "feedback": f"Could not grade answer automatically: {exc}",
        }

    parsed = _parse_json_safe(raw)
    if not parsed:
        return {
            "correct": False,
            "score": 0.0,
            "mistake_type": "misconception",
            "feedback": "Grader returned invalid JSON; please try submitting again.",
        }

    score = _clamp_score(parsed.get("score", 0.0))
    is_correct = score >= 0.6

    raw_mistake = parsed.get("mistake_type")
    if is_correct:
        mistake_type: Optional[str] = None
    else:
        norm = str(raw_mistake or "").strip().lower().replace(" ", "_")
        mistake_type = norm if norm in VALID_MISTAKE_TYPES else "misconception"

    feedback = str(parsed.get("feedback") or "").strip() or (
        "Good job!" if is_correct else "Review the concept and try again."
    )

    return {
        "correct": is_correct,
        "score": score,
        "mistake_type": mistake_type,
        "feedback": feedback,
    }
