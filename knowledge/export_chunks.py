# knowledge/export_chunks.py : save some real chunks to a JSON file for Arathi

import json
import os
from knowledge.parse import read_pdf
from knowledge.chunk import make_chunks

FILES = ["data/samples/typed_chapter1.pdf", "data/samples/typed_chapter2.pdf"]
PER_FILE = 8                       # how many chunks to take from each file
OUT = "tests/sample_chunks.json"


def main():
    out = []
    for path in FILES:
        chunks = make_chunks(read_pdf(path), os.path.basename(path))
        for c in chunks[:PER_FILE]:
            # concepts and prerequisites stay empty until Phase 3
            out.append({**c, "concepts": [], "prerequisites": []})

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"Wrote {len(out)} chunks to {OUT}")


if __name__ == "__main__":
    main()