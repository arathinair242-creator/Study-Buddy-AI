"""Tests for adaptive/scoring.py (Step 10)."""

from pathlib import Path

import pytest

from adaptive import db, scoring


def test_scoring_formula_values() -> None:
    assert scoring.compute_new_score(0.5, True) == pytest.approx(0.65, abs=1e-4)
    assert scoring.compute_new_score(0.5, False) == pytest.approx(0.35, abs=1e-4)


def test_difficulty_thresholds() -> None:
    assert scoring.get_difficulty(0.39) == "easy"
    assert scoring.get_difficulty(0.4) == "medium"
    assert scoring.get_difficulty(0.7) == "medium"
    assert scoring.get_difficulty(0.71) == "hard"


def test_weak_and_strong_concepts(tmp_path: Path) -> None:
    db_path = str(tmp_path / "scoring.db")
    db.init_db(db_path)
    db.add_student("arathi", db_path=db_path)
    db.set_mastery("arathi", "derivatives", 0.35, db_path=db_path)
    db.set_mastery("arathi", "gradient descent", 0.55, db_path=db_path)
    db.set_mastery("arathi", "loss function", 0.80, db_path=db_path)

    weak = [c["concept"] for c in scoring.weak_concepts("arathi", db_path=db_path)]
    strong = [c["concept"] for c in scoring.strong_concepts("arathi", db_path=db_path)]
    assert weak == ["derivatives"]
    assert strong == ["loss function"]
