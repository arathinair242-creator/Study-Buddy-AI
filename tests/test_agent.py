"""Tests for adaptive/agent.py (Step 10)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import config
from adaptive import agent, db, llm


def _mock_llm_sequence(responses: list[str]):
    idx = {"i": 0}

    def _fake_call(prompt: str, **kwargs) -> str:
        val = responses[min(idx["i"], len(responses) - 1)]
        idx["i"] += 1
        return val

    return _fake_call


def test_agent_wrong_with_weak_prereq_goes_to_explain_prereq(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_path = str(tmp_path / "agent1.db")
    db.init_db(db_path)
    db.add_student("arathi", db_path=db_path)
    db.set_mastery("arathi", "derivatives", 0.30, db_path=db_path)

    q_gd = json.dumps(
        {
            "q_id": "q1",
            "concept": "gradient descent",
            "difficulty": "medium",
            "type": "short",
            "question": "How does gradient descent update theta?",
            "options": [],
            "answer": "theta = theta - alpha * grad(L)",
            "explanation": "Moves opposite the gradient.",
            "source_chunk_id": "doc1_p4_c1",
        }
    )
    grade_wrong = json.dumps(
        {"correct": False, "score": 0.1, "mistake_type": "missing_prerequisite", "feedback": "Missed gradient."}
    )
    expl = "A derivative is the instantaneous rate of change (ML_notes.pdf p.1)."
    q_deriv = json.dumps(
        {
            "q_id": "q2",
            "concept": "derivatives",
            "difficulty": "easy",
            "type": "short",
            "question": "What is the derivative of x^2?",
            "options": [],
            "answer": "2x",
            "explanation": "Power rule.",
            "source_chunk_id": "doc1_p1_c1",
        }
    )

    monkeypatch.setattr(llm, "call_llm", _mock_llm_sequence([q_gd, grade_wrong, expl, q_deriv]))

    s0 = agent.start_session("arathi", "gradient descent", use_mock=True, db_path=db_path)
    assert s0["current_concept"] == "gradient descent"

    s1 = agent.submit_answer(s0, "wrong guess")
    assert s1["current_concept"] == "derivatives"
    assert "derivatives" in s1["why"].lower()
    assert s1["explanation"]


def test_agent_strong_score_advances_and_completes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_path = str(tmp_path / "agent2.db")
    db.init_db(db_path)
    db.add_student("arathi", db_path=db_path)
    db.set_mastery("arathi", "derivatives", 0.65, db_path=db_path)

    q_deriv = json.dumps(
        {
            "q_id": "q1",
            "concept": "derivatives",
            "difficulty": "medium",
            "type": "short",
            "question": "What is f'(x) for f(x)=x^2?",
            "options": [],
            "answer": "2x",
            "explanation": "Slope of tangent.",
            "source_chunk_id": "doc1_p1_c1",
        }
    )
    grade_right = json.dumps({"correct": True, "score": 1.0, "mistake_type": None, "feedback": "Correct!"})
    monkeypatch.setattr(llm, "call_llm", _mock_llm_sequence([q_deriv, grade_right]))

    s0 = agent.start_session("arathi", "derivatives", use_mock=True, db_path=db_path)
    s1 = agent.submit_answer(s0, "2x")
    # 0.7 * 0.65 + 0.3 * 1 = 0.755 > 0.7 -> goal reached!
    assert s1["status"] == "completed"


def test_agent_stops_at_max_steps(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_path = str(tmp_path / "agent3.db")
    db.init_db(db_path)
    db.add_student("arathi", db_path=db_path)

    q_deriv = json.dumps(
        {
            "q_id": "q1",
            "concept": "derivatives",
            "difficulty": "medium",
            "type": "short",
            "question": "What is a derivative?",
            "options": [],
            "answer": "Instantaneous rate of change.",
            "explanation": "Slope.",
            "source_chunk_id": "doc1_p1_c1",
        }
    )
    grade_wrong = json.dumps(
        {"correct": False, "score": 0.0, "mistake_type": "misconception", "feedback": "Incorrect."}
    )
    expl = "Derivative explanation."
    monkeypatch.setattr(
        llm,
        "call_llm",
        _mock_llm_sequence([q_deriv] + [grade_wrong, expl, q_deriv] * config.MAX_AGENT_STEPS),
    )

    state = agent.start_session("arathi", "derivatives", use_mock=True, db_path=db_path)
    for _ in range(config.MAX_AGENT_STEPS):
        if state.get("status") != "need_answer":
            break
        state = agent.submit_answer(state, "incorrect")

    assert state["step_count"] == config.MAX_AGENT_STEPS
    assert state["status"] == "stopped_max_steps"
