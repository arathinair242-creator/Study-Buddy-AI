# knowledge/tag_library.py : add concepts + prerequisites to chunks already in Chroma

import sys
import time
from knowledge.store import collection
from knowledge.concepts import QuotaExhaustedError, TaggingError, tag_chunk, save_prereqs


def tag_library(limit=None):
    data = collection.get(include=["documents", "metadatas"])
    todo = [
        (cid, text, meta)
        for cid, text, meta in zip(data["ids"], data["documents"], data["metadatas"])
        if "concepts" not in meta            # skip chunks that are already tagged
    ]
    if limit:
        todo = todo[:limit]
    print(f"Chunks in library: {collection.count()} | to tag now: {len(todo)}")

    done = 0
    for n, (cid, text, meta) in enumerate(todo, start=1):
        try:
            concepts, prereqs = tag_chunk(text)
        except QuotaExhaustedError as error:
            print(f"[{n}/{len(todo)}] {cid}: {error}; stopping batch to avoid more rejected requests")
            break
        except TaggingError as error:
            print(f"[{n}/{len(todo)}] {cid}: tagging failed: {error}; will retry next run")
            continue
        flat = sorted({p for c in concepts for p in prereqs.get(c, [])})
        save_prereqs(prereqs)
        new_meta = dict(meta)
        new_meta["concepts"] = "|".join(concepts)
        new_meta["prerequisites"] = "|".join(flat)
        collection.update(ids=[cid], metadatas=[new_meta])
        done += 1
        print(f"[{n}/{len(todo)}] {cid}: {concepts}")
        time.sleep(1)                         # go gently, avoids 429 errors
    print(f"Tagged {done} chunks.")


# Test with 3 chunks first: python -m knowledge.tag_library 3
# Tag everything:           python -m knowledge.tag_library
if __name__ == "__main__":
    tag_library(int(sys.argv[1]) if len(sys.argv) > 1 else None)