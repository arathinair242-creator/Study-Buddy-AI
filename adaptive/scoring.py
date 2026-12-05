"""Mastery score system (Step 5): EMA update, difficulty mapping, weak/strong queries."""

from __future__ import annotations

from typing import Any, Optional

import config
from adaptive import db, grader


def compute_new_score(old_score: float, correct: bool) -> float:
    """Apply new_score = 0.7 * old_score + 0.3 * (1 if correct else 0)."""
    updated = 0.7 * float(old_score) + 0.3 * (1.0 if correct else 0.0)
    return round(max(0.0, min(1.0, updated)), 4)


def get_difficulty(score: float) -> str:
    """Map mastery score to difficulty: <0.4 easy, 0.4..0.7 medium, >0.7 hard."""
    val = float(score)
    if val < config.EASY_BELOW:
        return "easy"
    if val <= config.HARD_ABOVE:
        return "medium"
    return "hard"


def process_answer(
    student_id: str,
    question: dict[str, Any],
    student_answer: str,
    *,
    session_id: str = "",
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    """Grade answer, save attempt, update mastery, and return new_score, next_difficulty, grade."""
    db.init_db(db_path)
    db.add_student(student_id, db_path=db_path)

    concept = str(question.get("concept", "")).strip().lower()
    q_id = str(question.get("q_id", "q_unknown"))
    q_text = str(question.get("question", ""))
    correct_answer = str(question.get("answer", ""))
    qtype = str(question.get("type", "short"))

    grade = grader.grade_answer(
        question=q_text,
        correct_answer=correct_answer,
        student_answer=student_answer,
        qtype=qtype,
        session_id=session_id,
        db_path=db_path,
    )

    db.save_attempt(
        student_id=student_id,
        concept=concept,
        q_id=q_id,
        question=q_text,
        student_answer=student_answer,
        correct=grade["correct"],
        score=grade["score"],
        mistake_type=grade["mistake_type"],
        db_path=db_path,
    )

    old_score = db.get_mastery(student_id, concept, db_path=db_path)
    if old_score is None:
        old_score = config.START_SCORE
    new_score = compute_new_score(old_score, grade["correct"])
    db.set_mastery(student_id, concept, new_score, db_path=db_path)

    return {
        "old_score": old_score,
        "new_score": new_score,
        "next_difficulty": get_difficulty(new_score),
        "grade": grade,
    }


def weak_concepts(student_id: str, db_path: Optional[str] = None) -> list[dict[str, Any]]:
    """Return concepts with mastery score below EASY_BELOW (0.4)."""
    rows = db.get_all_mastery(student_id, db_path=db_path)
    return [r for r in rows if float(r["score"]) < config.EASY_BELOW]


def strong_concepts(student_id: str, db_path: Optional[str] = None) -> list[dict[str, Any]]:
    """Return concepts with mastery score above HARD_ABOVE (0.7)."""
    rows = db.get_all_mastery(student_id, db_path=db_path)
    return [r for r in rows if float(r["score"]) > config.HARD_ABOVE]
