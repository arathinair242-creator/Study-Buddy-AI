"""Cost and performance metrics computed from the SQLite calls table (Step 10)."""

from __future__ import annotations

from typing import Any, Optional

import config
from adaptive import db

# Approximate USD per 1M tokens (input, output)
PRICING_PER_1M: dict[str, tuple[float, float]] = {
    "gemini-3.5-flash-lite": (0.10, 0.40),
    "gemini-2.5-flash": (0.15, 0.60),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
}


def estimate_call_cost(model: str, tokens_in: int, tokens_out: int) -> float:
    in_rate, out_rate = PRICING_PER_1M.get(model, (0.15, 0.60))
    return round((tokens_in * in_rate + tokens_out * out_rate) / 1_000_000, 6)


def get_metrics_summary(db_path: Optional[str] = None) -> dict[str, Any]:
    """Compute tokens per call, avg response time, call counts, and avg cost per session."""
    db.init_db(db_path)
    calls = db.get_all_calls(db_path=db_path)
    total_calls = len(calls)
    if total_calls == 0:
        return {
            "total_calls": 0,
            "generation_calls": 0,
            "grading_calls": 0,
            "tokens_per_call": 0.0,
            "total_tokens": 0,
            "avg_response_seconds": 0.0,
            "total_cost_usd": 0.0,
            "avg_cost_per_session_usd": 0.0,
            "sessions": 0,
        }

    total_tokens = sum(int(c["tokens_in"]) + int(c["tokens_out"]) for c in calls)
    total_seconds = sum(float(c["seconds"]) for c in calls)
    total_cost = sum(estimate_call_cost(c["model"], int(c["tokens_in"]), int(c["tokens_out"])) for c in calls)
    sessions = {c["session_id"] for c in calls if c.get("session_id")}

    grading_calls = sum(1 for c in calls if c["model"] == config.GRADER_MODEL)
    generation_calls = sum(1 for c in calls if c["model"] == config.GENERATION_MODEL)
    session_count = len(sessions) if sessions else 1

    return {
        "total_calls": total_calls,
        "generation_calls": generation_calls,
        "grading_calls": grading_calls,
        "tokens_per_call": round(total_tokens / total_calls, 1),
        "total_tokens": total_tokens,
        "avg_response_seconds": round(total_seconds / total_calls, 3),
        "total_cost_usd": round(total_cost, 6),
        "avg_cost_per_session_usd": round(total_cost / session_count, 6),
        "sessions": len(sessions),
    }
