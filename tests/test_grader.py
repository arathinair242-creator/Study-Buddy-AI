"""Tests for adaptive/grader.py (Step 10)."""

from __future__ import annotations

import json

import pytest

from adaptive import grader, llm


def test_grader_empty_answer() -> None:
    res = grader.grade_answer("What is a derivative?", "Rate of change", "   ")
    assert res["correct"] is False
    assert res["score"] == 0.0
    assert res["feedback"] == "No answer given"


def test_grader_mcq_skips_ai(monkeypatch: pytest.MonkeyPatch) -> None:
    def _should_not_call(*args, **kwargs):
        raise AssertionError("AI should not be called for MCQ grading")

    monkeypatch.setattr(llm, "call_llm", _should_not_call)
    res_ok = grader.grade_answer("Pick A", "A) 2x", "A) 2x", qtype="mcq")
    assert res_ok["correct"] is True
    assert res_ok["score"] == 1.0

    res_bad = grader.grade_answer("Pick A", "A) 2x", "B) x^2", qtype="mcq")
    assert res_bad["correct"] is False
    assert res_bad["score"] == 0.0


def test_grader_invalid_json_handled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(llm, "call_llm", lambda *a, **kw: "not valid json at all")
    res = grader.grade_answer("Q?", "Ans", "My answer")
    assert res["correct"] is False
    assert res["score"] == 0.0
    assert "invalid JSON" in res["feedback"]


def test_grader_clamps_score(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        llm,
        "call_llm",
        lambda *a, **kw: json.dumps(
            {"correct": True, "score": 1.8, "mistake_type": None, "feedback": "Great!"}
        ),
    )
    res_high = grader.grade_answer("Q?", "Ans", "My answer")
    assert res_high["score"] == 1.0
    assert res_high["correct"] is True

    monkeypatch.setattr(
        llm,
        "call_llm",
        lambda *a, **kw: json.dumps(
            {"correct": False, "score": -0.4, "mistake_type": "misconception", "feedback": "Nope"}
        ),
    )
    res_low = grader.grade_answer("Q?", "Ans", "My answer")
    assert res_low["score"] == 0.0
    assert res_low["correct"] is False
