"""Adapter connecting Lavanya's knowledge/ module or falling back to stub.py (Step 8)."""

from __future__ import annotations

import inspect
import os
from typing import Any, Optional

import config
from adaptive import stub


def _normalize_chunk(chunk: dict[str, Any]) -> dict[str, Any]:
    """Normalize Lavanya's chunk fields to the agreed contract."""
    concepts = chunk.get("concepts")
    if concepts is None:
        single = chunk.get("concept")
        concepts = [single] if single else []
    return {
        "chunk_id": str(chunk.get("chunk_id", "")),
        "text": str(chunk.get("text", "")),
        "source": str(chunk.get("source") or chunk.get("doc_name") or "notes.pdf"),
        "page": int(chunk.get("page", 1)),
        "upload_type": str(chunk.get("upload_type", "pdf")),
        "concepts": [str(c).lower() for c in concepts],
        "prerequisites": [str(p).lower() for p in chunk.get("prerequisites", [])],
    }


def _get_live_retrieve():
    try:
        from knowledge.retrieve import retrieve as kb_retrieve  # type: ignore

        if callable(kb_retrieve):
            return kb_retrieve
    except Exception:
        pass
    return None


def retrieve(
    query: str,
    concept: Optional[str] = None,
    k: int = config.TOP_K,
    use_mock: Optional[bool] = None,
) -> list[dict[str, Any]]:
    """Retrieve top-k chunks from knowledge/retrieve.py or stub.py."""
    mock_flag = config.USE_MOCK if use_mock is None else use_mock
    if not mock_flag:
        kb_retrieve = _get_live_retrieve()
        if kb_retrieve is not None:
            try:
                params = inspect.signature(kb_retrieve).parameters
                if "concept" in params:
                    results = kb_retrieve(query, concept=concept, k=k)
                    if not results and concept:
                        results = kb_retrieve(query, concept=None, k=k)
                else:
                    results = kb_retrieve(query, k=k)
                if results is not None:
                    return [_normalize_chunk(dict(c)) for c in results]
            except Exception:
                pass
    return stub.retrieve_stub(query, concept=concept, k=k)


def get_prereqs(concept: str, use_mock: Optional[bool] = None) -> list[str]:
    """Return prerequisite concepts from knowledge/concepts.py or stub.py."""
    mock_flag = config.USE_MOCK if use_mock is None else use_mock
    if not mock_flag:
        try:
            from knowledge.concepts import get_prereqs as kb_prereqs  # type: ignore

            if callable(kb_prereqs):
                res = kb_prereqs(concept)
                if res:
                    return [str(p).strip().lower() for p in res if str(p).strip()]
        except Exception:
            pass
    return stub.get_prereqs_stub(concept)


def ingest(file_or_text: Any, **kwargs: Any) -> dict[str, Any]:
    """Forward PDF/PPTX file or reviewed OCR text to knowledge/ingest.py when USE_MOCK is False."""
    if config.USE_MOCK:
        return {
            "status": "mock",
            "message": "Mock mode is enabled (USE_MOCK=True). Turn off Use Mock Notes to save to Chroma.",
        }

    try:
        from knowledge.ingest import ingest as kb_ingest, save_reviewed_text  # type: ignore

        if isinstance(file_or_text, str) and os.path.exists(file_or_text):
            res = kb_ingest(file_or_text)
            if res.get("error"):
                return {"status": "error", "message": res["error"]}
            return {"status": "ok", "saved_chunks": res.get("chunks_saved", 0), "source": res.get("source", "")}

        source = str(kwargs.get("source") or "handwritten_notes.txt")
        saved = save_reviewed_text(str(file_or_text), source)
        return {"status": "ok", "saved_chunks": saved, "source": source}
    except Exception as exc:
        return {"status": "error", "message": f"Ingest failed: {exc}"}


def ocr_image(path: str) -> dict[str, Any]:
    """Call Lavanya's extract_handwriting_text(path) (or read_handwriting fallback)."""
    try:
        from knowledge.ingest import extract_handwriting_text  # type: ignore

        return dict(extract_handwriting_text(path))
    except Exception:
        try:
            from knowledge.ocr import read_handwriting  # type: ignore

            return dict(read_handwriting(path))
        except Exception as exc:
            return {"text": "", "error": f"OCR unavailable: {exc}"}
