# knowledge/chunk.py : cut page text into small pieces (chunks)

import os
from config import CHUNK_WORDS, CHUNK_OVERLAP

MIN_WORDS = 20   # ignore pieces too short to be useful


def make_chunks(pages, source, upload_type="pdf"):
    """
    pages: list of {"text": "...", "page": 1} (from read_pdf)
    source: the file name, for example "typed_chapter1.pdf"
    Returns a list of chunks in the agreed format.
    """
    chunks = []
    step = CHUNK_WORDS - CHUNK_OVERLAP   # how far we move forward each time

    for p in pages:
        words = p["text"].split()        # also fixes odd line breaks
        start = 0
        number = 0
        while start < len(words):
            piece_words = words[start:start + CHUNK_WORDS]
            if len(piece_words) >= MIN_WORDS:
                chunks.append({
                    "chunk_id": f"{source}_p{p['page']}_c{number}",
                    "text": " ".join(piece_words),
                    "source": source,
                    "page": p["page"],
                    "upload_type": upload_type,
                })
                number += 1
            if start + CHUNK_WORDS >= len(words):   # reached the end of the page
                break
            start += step
    return chunks


# Test: python -m knowledge.chunk data/samples/typed_chapter1.pdf
if __name__ == "__main__":
    import sys
    from knowledge.parse import read_pdf

    path = sys.argv[1]
    source = os.path.basename(path)
    chunks = make_chunks(read_pdf(path), source)

    sizes = [len(c["text"].split()) for c in chunks]
    print(f"Chunks made: {len(chunks)}")
    print(f"Average words per chunk: {sum(sizes) // len(sizes)}")
    print(f"Biggest chunk: {max(sizes)} words, smallest: {min(sizes)} words")
    sample = chunks[min(3, len(chunks) - 1)]
    print("--- Sample chunk ---")
    print(sample["chunk_id"], "| page", sample["page"])
    print(sample["text"][:300])