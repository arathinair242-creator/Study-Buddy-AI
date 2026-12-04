# tests/try_ingest.py : test ingest() on different files, no AI calls

import sys
from knowledge.ingest import ingest
from knowledge.store import collection

paths = sys.argv[1:] or ["data/samples/typed_chapter1.pdf", "data/samples/not_a_real_file.pdf", "README.md"]

for p in paths:
    before = collection.count()
    r = ingest(p)
    print(f"{p}\n   -> {r}\n   library: {before} -> {collection.count()}")

# run the first file again to prove there are no duplicates
r = ingest(paths[0])
print(f"Again: {paths[0]} -> library {collection.count()} (should match the number above)")