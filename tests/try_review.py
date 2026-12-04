# tests/try_review.py : test the review-and-save flow without any AI call

from knowledge.ingest import save_reviewed_text
from knowledge.retrieve import retrieve
from knowledge.store import collection

SAMPLE = """Q5) What is a router?
-> A router is a device that forwards data packets between networks.
It reads the destination IP address and chooses the best path.
Routers connect a home network to the internet."""

before = collection.count()
n = save_reviewed_text(SAMPLE, "test_review_page.jpeg")
print(f"Saved {n} chunk(s). Library: {before} -> {collection.count()}")

n2 = save_reviewed_text(SAMPLE, "test_review_page.jpeg")      # save again
print(f"Saved again: library now {collection.count()} (should be the same as above)")

for c in retrieve("what does a router do?", k=2):
    print(c["source"], "| page", c["page"], "| distance", c["distance"])

# clean up the test data
collection.delete(where={"source": "test_review_page.jpeg"})
print("Cleaned up. Library:", collection.count())