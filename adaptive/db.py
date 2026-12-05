"""SQLite database layer (Step 2) with exact schema and parameterised queries."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator, Optional

import config


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_db_path(db_path: Optional[str] = None) -> str:
    path = db_path or config.SQLITE_PATH
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    return path


@contextmanager
def get_connection(db_path: Optional[str] = None) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(get_db_path(db_path))
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Optional[str] = None) -> None:
    """Create the 5 core SQLite tables (plus agent_states for session persistence)."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS students (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS concepts (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                concept TEXT NOT NULL,
                q_id TEXT NOT NULL,
                question TEXT NOT NULL,
                student_answer TEXT NOT NULL,
                correct INTEGER NOT NULL,
                score REAL NOT NULL,
                mistake_type TEXT,
                timestamp TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS mastery (
                student_id TEXT NOT NULL,
                concept TEXT NOT NULL,
                score REAL NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (student_id, concept)
            );

            CREATE TABLE IF NOT EXISTS calls (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL DEFAULT '',
                model TEXT NOT NULL,
                tokens_in INTEGER NOT NULL DEFAULT 0,
                tokens_out INTEGER NOT NULL DEFAULT 0,
                seconds REAL NOT NULL DEFAULT 0.0,
                timestamp TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS agent_states (
                session_id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                state_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )


def add_student(student_id: str, name: Optional[str] = None, db_path: Optional[str] = None) -> dict[str, Any]:
    """Insert a student if missing and return the record."""
    sid = (student_id or "").strip()
    if not sid:
        raise ValueError("student_id must not be empty.")
    display_name = (name or sid).strip()
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT id, name FROM students WHERE id = ?", (sid,)).fetchone()
        if row is None:
            conn.execute("INSERT INTO students (id, name) VALUES (?, ?)", (sid, display_name))
            row = conn.execute("SELECT id, name FROM students WHERE id = ?", (sid,)).fetchone()
    return dict(row)


def _ensure_student_exists(conn: sqlite3.Connection, student_id: str) -> str:
    sid = (student_id or "").strip()
    if not sid:
        raise ValueError("student_id must not be empty.")
    row = conn.execute("SELECT id FROM students WHERE id = ?", (sid,)).fetchone()
    if row is None:
        raise ValueError(f"Student '{sid}' does not exist. Call add_student() first.")
    return sid


def _validate_score(score: float) -> float:
    val = float(score)
    if val < 0.0 or val > 1.0:
        raise ValueError(f"Score must be between 0 and 1, got {val}.")
    return round(val, 4)


def add_concept(concept: str, db_path: Optional[str] = None) -> None:
    c_norm = (concept or "").strip().lower()
    if not c_norm:
        return
    with get_connection(db_path) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO concepts (id, name) VALUES (?, ?)",
            (c_norm, c_norm),
        )


def save_attempt(
    student_id: str,
    concept: str,
    q_id: str,
    question: str,
    student_answer: str,
    correct: bool,
    score: float,
    mistake_type: Optional[str],
    db_path: Optional[str] = None,
) -> int:
    """Validate and save one quiz attempt."""
    valid_score = _validate_score(score)
    c_norm = (concept or "").strip().lower()
    if not c_norm:
        raise ValueError("concept must not be empty.")
    with get_connection(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        conn.execute("INSERT OR IGNORE INTO concepts (id, name) VALUES (?, ?)", (c_norm, c_norm))
        cur = conn.execute(
            """
            INSERT INTO attempts (
                student_id, concept, q_id, question, student_answer,
                correct, score, mistake_type, timestamp
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sid,
                c_norm,
                q_id,
                question,
                student_answer,
                1 if correct else 0,
                valid_score,
                mistake_type,
                _utc_now(),
            ),
        )
        return int(cur.lastrowid)


def get_mastery(student_id: str, concept: str, db_path: Optional[str] = None) -> Optional[float]:
    """Return stored mastery score for (student_id, concept), or None if unseen."""
    c_norm = (concept or "").strip().lower()
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT score FROM mastery WHERE student_id = ? AND concept = ?",
            (student_id, c_norm),
        ).fetchone()
    return float(row["score"]) if row else None


def get_all_mastery(student_id: str, db_path: Optional[str] = None) -> list[dict[str, Any]]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT student_id, concept, score, updated_at FROM mastery WHERE student_id = ? ORDER BY score ASC, concept ASC",
            (student_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def set_mastery(student_id: str, concept: str, score: float, db_path: Optional[str] = None) -> float:
    """Validate and upsert mastery score (0 to 1) for (student_id, concept)."""
    valid_score = _validate_score(score)
    c_norm = (concept or "").strip().lower()
    if not c_norm:
        raise ValueError("concept must not be empty.")
    with get_connection(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        conn.execute("INSERT OR IGNORE INTO concepts (id, name) VALUES (?, ?)", (c_norm, c_norm))
        conn.execute(
            """
            INSERT INTO mastery (student_id, concept, score, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(student_id, concept) DO UPDATE SET
                score = excluded.score,
                updated_at = excluded.updated_at
            """,
            (sid, c_norm, valid_score, _utc_now()),
        )
    return valid_score


def log_call(
    session_id: str,
    model: str,
    tokens_in: int,
    tokens_out: int,
    seconds: float,
    db_path: Optional[str] = None,
) -> int:
    """Record one AI API call in the calls table."""
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO calls (session_id, model, tokens_in, tokens_out, seconds, timestamp)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (session_id or "", model, int(tokens_in), int(tokens_out), round(float(seconds), 4), _utc_now()),
        )
        return int(cur.lastrowid)


def get_history(student_id: str, limit: int = 50, db_path: Optional[str] = None) -> list[dict[str, Any]]:
    """Return recent quiz attempts for a student."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM attempts WHERE student_id = ? ORDER BY id DESC LIMIT ?",
            (student_id, int(limit)),
        ).fetchall()
    return [dict(r) for r in rows]


def get_all_calls(db_path: Optional[str] = None) -> list[dict[str, Any]]:
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM calls ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def save_agent_state(session_id: str, student_id: str, state: dict[str, Any], db_path: Optional[str] = None) -> None:
    """Persist LangGraph agent state to SQLite so browser refresh does not lose progress."""
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO agent_states (session_id, student_id, state_json, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                state_json = excluded.state_json,
                updated_at = excluded.updated_at
            """,
            (session_id, student_id, json.dumps(state), _utc_now()),
        )


def load_agent_state(session_id: str, db_path: Optional[str] = None) -> Optional[dict[str, Any]]:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT state_json FROM agent_states WHERE session_id = ?", (session_id,)).fetchone()
    if not row:
        return None
    return json.loads(row["state_json"])
