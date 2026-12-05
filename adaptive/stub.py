"""Stub retrieval reading data/fake_chunks.json (Step 3)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

import config

FAKE_CHUNKS_PATH = Path(__file__).resolve().parent.parent / "data" / "fake_chunks.json"


def _load_fake_chunks() -> list[dict[str, Any]]:
    if not FAKE_CHUNKS_PATH.exists():
        return []
    with FAKE_CHUNKS_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def retrieve_stub(query: str, concept: Optional[str] = None, k: int = config.TOP_K) -> list[dict[str, Any]]:
    """Return top-k matching chunks from data/fake_chunks.json."""
    chunks = _load_fake_chunks()
    if not chunks:
        return []

    q_words = {w.strip(".,?!").lower() for w in (query or "").split() if len(w) > 2}
    c_norm = concept.strip().lower() if concept else None

    scored: list[tuple[float, dict[str, Any]]] = []
    for ch in chunks:
        ch_concepts = [str(c).lower() for c in ch.get("concepts", [])]
        ch_text = str(ch.get("text", "")).lower()
        score = 0.0
        if c_norm and any(c_norm == c or c_norm in c for c in ch_concepts):
            score += 5.0
        for w in q_words:
            if any(w in c for c in ch_concepts):
                score += 2.0
            if w in ch_text:
                score += 0.5
        if score > 0:
            scored.append((score, ch))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in scored[:k]]


def get_prereqs_stub(concept: str) -> list[str]:
    """Return prerequisite concepts for `concept` from data/fake_chunks.json."""
    c_norm = (concept or "").strip().lower()
    if not c_norm:
        return []
    prereqs: list[str] = []
    for ch in _load_fake_chunks():
        ch_concepts = [str(c).lower() for c in ch.get("concepts", [])]
        if c_norm in ch_concepts:
            for p in ch.get("prerequisites", []):
                p_norm = str(p).strip().lower()
                if p_norm and p_norm not in prereqs:
                    prereqs.append(p_norm)
    return prereqs
