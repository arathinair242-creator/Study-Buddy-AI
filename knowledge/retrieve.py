# knowledge/retrieve.py : find the chunks that best match a question

from config import TOP_K
from knowledge.store import embed, collection


def retrieve(query, k=TOP_K, source=None):
    """Return the k chunks closest in meaning to the query (smaller distance = closer)."""
    if not query or not query.strip():
        return []
    if collection.count() == 0:
        return []

    where = {"source": source} if source else None
    result = collection.query(
        query_embeddings=embed([query]),
        n_results=min(k, collection.count()),
        where=where,
    )

    chunks = []
    for cid, text, meta, dist in zip(
        result["ids"][0],
        result["documents"][0],
        result["metadatas"][0],
        result["distances"][0],
    ):
        chunks.append({"chunk_id": cid, "text": text, "distance": round(dist, 3), **meta})
    return chunks


if __name__ == "__main__":
    import sys
    question = " ".join(sys.argv[1:])
    print(f"Question: {question}\n")
    for i, c in enumerate(retrieve(question), start=1):
        print(f"[{i}] {c['source']} | page {c['page']} | distance {c['distance']}")
        print(f"    {c['text'][:200]}...\n")