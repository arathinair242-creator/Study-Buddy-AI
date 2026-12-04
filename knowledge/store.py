# knowledge/store.py : turn chunks into numbers and save them in Chroma

import os
import chromadb
from sentence_transformers import SentenceTransformer
from config import EMBED_MODEL, CHROMA_PATH, COLLECTION

# The embedding model (downloads once, the first time you run this)
model = SentenceTransformer(EMBED_MODEL)

# The vector database, saved on disk so it survives a restart
client = chromadb.PersistentClient(path=CHROMA_PATH)
collection = client.get_or_create_collection(COLLECTION)


def embed(texts):
    """Turn a list of texts into a list of 384-number vectors."""
    return model.encode(texts, normalize_embeddings=True).tolist()


def delete_source(source):
    """Remove all stored chunks belonging to a given source filename."""
    if not source:
        return
    collection.delete(where={"source": source})


def list_sources():
    """Return sorted list of unique source filenames currently in the library."""
    if collection.count() == 0:
        return []
    data = collection.get(include=["metadatas"])
    return sorted({m["source"] for m in data["metadatas"] if m and "source" in m})


def save_chunks(chunks, batch_size=64):
    """Save chunks into Chroma. Safe to run twice: same chunk_id is replaced, not duplicated."""
    for i in range(0, len(chunks), batch_size):
        batch = chunks[i:i + batch_size]
        texts = [c["text"] for c in batch]
        collection.upsert(
            ids=[c["chunk_id"] for c in batch],
            documents=texts,
            embeddings=embed(texts),
           
                        metadatas=[{
                "source": c["source"],
                "page": c["page"],
                "upload_type": c["upload_type"],
                **({"concepts": "|".join(c["concepts"])} if c.get("concepts") else {}),
                **({"prerequisites": "|".join(c["prerequisites"])} if c.get("prerequisites") else {}),
            } for c in batch],
        )
    return len(chunks)


# Test: python -m knowledge.store data/samples/typed_chapter1.pdf
if __name__ == "__main__":
    import sys
    from knowledge.parse import read_pdf
    from knowledge.chunk import make_chunks

    path = sys.argv[1]
    source = os.path.basename(path)
    chunks = make_chunks(read_pdf(path), source)
    saved = save_chunks(chunks)
    print(f"Saved {saved} chunks from {source}")
    print(f"Total chunks in library now: {collection.count()}")