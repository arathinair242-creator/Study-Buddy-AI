# knowledge/retrieve.py : find the chunks that best match a question

from config import TOP_K
from knowledge.store import embed, collection
from knowledge.concepts import clean


def _split(value):
    return [x for x in (value or "").split("|") if x]


def retrieve(query, concept=None, k=TOP_K, source=None):
    """Return the k chunks closest in meaning to the query (smaller distance = closer).
    If concept is given, only chunks tagged with that concept are returned."""
    if not query or not query.strip():
        return []
    total = collection.count()
    if total == 0:
        return []

    where = {"source": source} if source else None
    wanted = clean(concept) if concept else None
    fetch = min(max(k * 10, 50) if wanted else k, total)      # fetch extra, then filter in Python

    result = collection.query(
        query_embeddings=embed([query]),
        n_results=fetch,
        where=where,
    )

    chunks = []
    for cid, text, meta, dist in zip(
        result["ids"][0],
        result["documents"][0],
        result["metadatas"][0],
        result["distances"][0],
    ):
        meta = dict(meta)
        meta["concepts"] = _split(meta.get("concepts"))
        meta["prerequisites"] = _split(meta.get("prerequisites"))
        if wanted and wanted not in meta["concepts"]:
            continue
        chunks.append({"chunk_id": cid, "text": text, "distance": round(dist, 3), **meta})
    return chunks[:k]


if __name__ == "__main__":
    import sys
    question = " ".join(sys.argv[1:])
    print(f"Question: {question}\n")
    for i, c in enumerate(retrieve(question), start=1):
        print(f"[{i}] {c['source']} | page {c['page']} | distance {c['distance']}")
        print(f"    concepts: {c['concepts']}")
        print(f"    {c['text'][:200]}...\n")