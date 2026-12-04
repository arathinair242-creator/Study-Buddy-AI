"""Public knowledge-side API for Arathi's adaptive/ and app/ modules (lazy-loaded)."""

_EXPORTS = {
    "ingest": ("knowledge.ingest", "ingest"),
    "extract_handwriting_text": ("knowledge.ingest", "extract_handwriting_text"),
    "save_reviewed_text": ("knowledge.ingest", "save_reviewed_text"),
    "retrieve": ("knowledge.retrieve", "retrieve"),
    "get_prereqs": ("knowledge.concepts", "get_prereqs"),
    "ask": ("knowledge.ask", "ask"),
}


def __getattr__(name):
    if name in _EXPORTS:
        module_name, attr_name = _EXPORTS[name]
        module = __import__(module_name, fromlist=[attr_name])
        return getattr(module, attr_name)
    raise AttributeError(f"module 'knowledge' has no attribute {name!r}")


__all__ = list(_EXPORTS)
