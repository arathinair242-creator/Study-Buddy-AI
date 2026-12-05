"""Quiz question generator grounded in retrieved chunks (Step 3)."""

from __future__ import annotations

import json
import re
import uuid
from typing import Any, Optional

import config
from adaptive import llm, retrieval_adapter


def _strip_code_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _parse_json_strict(raw_text: str) -> dict[str, Any]:
    cleaned = _strip_code_fences(raw_text)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if not match:
            raise ValueError("Response did not contain JSON.")
        return json.loads(match.group(0))


def generate_question(
    concept: str,
    difficulty: str = "medium",
    qtype: str = "short",
    *,
    session_id: str = "",
    use_mock: Optional[bool] = None,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    """Generate one quiz question grounded ONLY in retrieved chunks."""
    c_norm = (concept or "").strip().lower()
    if not c_norm:
        return {"error": "Please choose a valid concept before generating a question."}

    diff_norm = (difficulty or "medium").strip().lower()
    if diff_norm not in {"easy", "medium", "hard"}:
        diff_norm = "medium"

    qtype_norm = (qtype or "short").strip().lower()
    if qtype_norm not in {"mcq", "short"}:
        qtype_norm = "short"

    chunks = retrieval_adapter.retrieve(c_norm, concept=c_norm, k=config.TOP_K, use_mock=use_mock)
    if not chunks:
        return {"error": f"No study material found for '{c_norm}'. Please upload notes on this topic first."}

    chunk_map = {ch["chunk_id"]: ch for ch in chunks}
    context_text = "\n\n".join(
        f"[{ch['chunk_id']}] (source: {ch['source']}, page: {ch['page']})\n{ch['text']}" for ch in chunks
    )

    mcq_rule = (
        '"options": ["A) ...", "B) ...", "C) ...", "D) ..."], "answer": "Exact matching option text e.g. A) ..."'
        if qtype_norm == "mcq"
        else '"options": [], "answer": "Concise reference answer from the notes"'
    )

    prompt = (
        "Use ONLY this context. Return ONLY JSON.\n"
        f"Concept: {c_norm}\n"
        f"Difficulty: {diff_norm}\n"
        f"Question type: {qtype_norm}\n\n"
        f"Context:\n{context_text}\n\n"
        "Required JSON format:\n"
        "{\n"
        f'  "q_id": "q_{uuid.uuid4().hex[:6]}",\n'
        f'  "concept": "{c_norm}",\n'
        f'  "difficulty": "{diff_norm}",\n'
        f'  "type": "{qtype_norm}",\n'
        '  "question": "...",\n'
        f"  {mcq_rule},\n"
        '  "explanation": "Short explanation citing the note",\n'
        '  "source_chunk_id": "One exact chunk_id from the context above"\n'
        "}"
    )

    last_error = "Could not generate a valid quiz question."
    for attempt in range(2):  # retry once if parsing fails or source_chunk_id is invalid
        try:
            raw = llm.call_llm(
                prompt,
                model=config.GENERATION_MODEL,
                temperature=0.2 if attempt == 0 else 0.0,
                session_id=session_id,
                use_cache=(attempt == 0),
                db_path=db_path,
            )
            parsed = _parse_json_strict(raw)
        except Exception as exc:
            last_error = str(exc)
            continue

        chunk_id = str(parsed.get("source_chunk_id", "")).strip()
        if chunk_id not in chunk_map:
            last_error = f"Rejected generated question: invalid source_chunk_id '{chunk_id}'."
            continue

        question_text = str(parsed.get("question", "")).strip()
        answer_text = str(parsed.get("answer", "")).strip()
        if not question_text or not answer_text:
            last_error = "Generated JSON was missing question or answer."
            continue

        ch = chunk_map[chunk_id]
        options = parsed.get("options") if qtype_norm == "mcq" else []
        if qtype_norm == "mcq" and (not isinstance(options, list) or len(options) < 2):
            last_error = "MCQ question did not include valid options."
            continue

        return {
            "q_id": str(parsed.get("q_id") or f"q_{uuid.uuid4().hex[:8]}"),
            "concept": c_norm,
            "difficulty": diff_norm,
            "type": qtype_norm,
            "question": question_text,
            "options": options,
            "answer": answer_text,
            "explanation": str(parsed.get("explanation") or ch["text"]).strip(),
            "source": ch["source"],
            "page": ch["page"],
            "source_chunk_id": chunk_id,
        }

    return {"error": last_error}
