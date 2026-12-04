# knowledge/answer.py : prepare a grounded prompt for the AI

from config import MAX_DISTANCE
from knowledge.retrieve import retrieve

NOT_FOUND = "I could not find this in your notes."


def build_prompt(question, chunks):
    """Put the chunks and the question into one prompt."""
    context = "\n\n".join(
        f"[{i}] ({c['source']}, page {c['page']})\n{c['text']}"
        for i, c in enumerate(chunks, start=1)
    )
    return (
        "You are a study assistant. Answer the question using ONLY the context below.\n"
        f"If the answer is not in the context, reply exactly: {NOT_FOUND}\n"
        "After your answer, list the sources you used as (file, page).\n\n"
        f"Context:\n{context}\n\n"
        f"Question: {question}"
    )


def prepare(question):
    """Return (prompt, chunks). The prompt is None when the notes don't cover the question."""
    chunks = retrieve(question)
    if not chunks or chunks[0]["distance"] > MAX_DISTANCE:
        return None, chunks
    return build_prompt(question, chunks), chunks


# Test: python -m knowledge.answer "your question"
if __name__ == "__main__":
    import sys
    question = " ".join(sys.argv[1:])
    prompt, chunks = prepare(question)
    if prompt is None:
        print(NOT_FOUND)
    else:
        print(prompt[:1500])
        print("\n... (prompt cut for display)")