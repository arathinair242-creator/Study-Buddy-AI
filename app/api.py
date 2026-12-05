"""FastAPI backend exposing quiz, grading, dashboard, and n8n weak-concepts endpoints."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

import config
from adaptive import db, metrics, quiz, scoring


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="Adaptive AI Learning Assistant API", version="0.1.0", lifespan=lifespan)


class QuizGenerateRequest(BaseModel):
    student_id: str = "arathi"
    concept: str
    difficulty: Optional[str] = None
    qtype: str = "short"


class QuizGradeRequest(BaseModel):
    student_id: str = "arathi"
    session_id: str = ""
    q_id: str = "q_api"
    concept: str
    question: str
    answer: str
    student_answer: str
    type: str = "short"


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/weak-concepts/{student_id}")
def get_weak_concepts(student_id: str) -> dict[str, Any]:
    """Endpoint for n8n daily Telegram reminder (Phase 5 Extra A)."""
    db.init_db()
    weak = scoring.weak_concepts(student_id)
    if weak:
        topics_text = ", ".join(item["concept"] for item in weak)
        reminder = f"Today: revise {topics_text}."
    else:
        reminder = "Great job! No weak topics right now."
    return {
        "student_id": student_id,
        "weak_concepts": weak,
        "reminder_message": reminder,
    }


@app.post("/quiz/generate")
def api_generate_quiz(req: QuizGenerateRequest) -> dict[str, Any]:
    db.init_db()
    db.add_student(req.student_id)
    diff = req.difficulty
    if not diff:
        score = db.get_mastery(req.student_id, req.concept)
        diff = scoring.get_difficulty(score if score is not None else config.START_SCORE)
    res = quiz.generate_question(concept=req.concept, difficulty=diff, qtype=req.qtype)
    if "error" in res:
        raise HTTPException(status_code=400, detail=res["error"])
    return res


@app.post("/quiz/grade")
def api_grade_quiz(req: QuizGradeRequest) -> dict[str, Any]:
    db.init_db()
    db.add_student(req.student_id)
    question_dict = {
        "q_id": req.q_id,
        "concept": req.concept,
        "question": req.question,
        "answer": req.answer,
        "type": req.type,
    }
    return scoring.process_answer(
        student_id=req.student_id,
        question=question_dict,
        student_answer=req.student_answer,
        session_id=req.session_id,
    )


@app.get("/dashboard/{student_id}")
def api_dashboard(student_id: str) -> dict[str, Any]:
    db.init_db()
    return {
        "student_id": student_id,
        "mastery": db.get_all_mastery(student_id),
        "weak_concepts": scoring.weak_concepts(student_id),
        "strong_concepts": scoring.strong_concepts(student_id),
        "history": db.get_history(student_id, limit=20),
        "metrics": metrics.get_metrics_summary(),
    }
