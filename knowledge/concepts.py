import json, re
from pathlib import Path
from knowledge.ask import generate   # returns (text, error)

PREREQ_FILE = Path("data/prereqs.json")

PROMPT = """You are tagging study notes.
Return ONLY JSON in this exact shape:
{{"concepts": ["..."], "prerequisites": {{"<concept>": ["<basic topic>", ...]}}}}

Rules:
- 1 to 3 concepts that this text actually teaches.
- For each concept, list 0 to 3 basic topics a student must know first.
- Short lowercase names (e.g. "gradient descent", not a full sentence).

TEXT:
{text}
"""

def clean(name: str) -> str:
    """Lowercase, trim, collapse spaces so 'Gradient  Descent' == 'gradient descent'."""
    return re.sub(r"\s+", " ", name.strip().lower())

def _parse_json(raw: str):
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", raw):
        try:
            data, _ = decoder.raw_decode(raw[match.start():])
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            return data
    return None


class TaggingError(RuntimeError):
    """Raised when a chunk cannot be tagged from the model response."""


class QuotaExhaustedError(TaggingError):
    """Raised when the model provider will reject further requests for quota."""


def tag_chunk(text: str):
    """Return concepts and prerequisites, or raise TaggingError with the cause."""
    out, err = generate(PROMPT.format(text=text[:3000]))
    if out is None:
        message = err or "no response returned"
        error_type = QuotaExhaustedError if "quota exhausted" in message.lower() else TaggingError
        raise error_type(f"AI request failed: {message}")

    data = _parse_json(out)
    if not isinstance(data, dict):
        raise TaggingError("AI reply did not contain a valid JSON object.")

    raw_concepts = data.get("concepts")
    raw_prereqs = data.get("prerequisites")
    if not isinstance(raw_concepts, list) or not isinstance(raw_prereqs, dict):
        raise TaggingError("AI reply has an invalid schema; expected concepts and prerequisites.")

    concepts = sorted({clean(c) for c in raw_concepts if isinstance(c, str) and clean(c)})
    if not concepts:
        raise TaggingError("AI reply contained no usable concepts.")

    prereqs = {
        clean(k): sorted({clean(p) for p in v if isinstance(p, str)} - {clean(k)})
        for k, v in data.get("prerequisites", {}).items()
        if isinstance(k, str) and isinstance(v, list) and clean(k)
    }
    return concepts, prereqs

def _load() -> dict:
    return json.loads(PREREQ_FILE.read_text()) if PREREQ_FILE.exists() else {}

def save_prereqs(new: dict):
    """Merge into the topic -> prerequisites dictionary."""
    table = _load()
    for concept, plist in new.items():
        table[concept] = sorted(set(table.get(concept, [])) | set(plist))
    PREREQ_FILE.parent.mkdir(exist_ok=True)
    PREREQ_FILE.write_text(json.dumps(table, indent=2))

def get_prereqs(concept: str) -> list[str]:
    return _load().get(clean(concept), [])

def tag_all(chunks: list[dict]):
    """chunks: list of dicts with 'text'. Adds 'concepts' and 'prerequisites' keys."""
    for ch in chunks:
        concepts, prereqs = tag_chunk(ch["text"])
        ch["concepts"] = concepts
        ch["prerequisites"] = sorted({p for c in concepts for p in prereqs.get(c, [])})
        save_prereqs(prereqs)
    return chunks

if __name__ == "__main__":
    sample = (
        "Gradient descent is an algorithm that updates model weights "
        "step by step to reduce the loss. It uses the derivative of the "
        "loss function to decide which direction to move."
    )
    concepts, prereqs = tag_chunk(sample)
    print("CONCEPTS:", concepts)
    print("PREREQS :", prereqs)
    save_prereqs(prereqs)
    print("get_prereqs('gradient descent') ->", get_prereqs("gradient descent"))