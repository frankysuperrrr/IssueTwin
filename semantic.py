"""Compare IssueTwin's keyword search with MiniLM on the same SQLite reports."""

import numpy as np

from search import keyword, top

NAME = "sentence-transformers/all-MiniLM-L6-v2"
EXAMPLE = "Suddenly online again and my bill was recorded twice"


def load():
    from fastembed import TextEmbedding
    return TextEmbedding(model_name=NAME, threads=2)


def encode(model, texts):
    """Turn each sentence into a vector, then scale each vector to unit length."""
    vectors = np.stack(list(model.embed(texts)))
    lengths = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.maximum(lengths, 1e-12)


def semantic(query, rows, model, matrix):
    """Return the three highest cosine similarities using the existing ranker."""
    if not query.strip() or not rows:
        return []
    query_vector = encode(model, [query])[0]
    # For unit vectors, the dot product is cosine similarity.
    scores = matrix @ query_vector
    return top(rows, scores)


def show(label, matches):
    print(f"\n{label}")
    if not matches:
        print("  No matching words.")
    for number, title, score in matches:
        print(f"  #{number}  {score:.3f}  {title}")


def main():
    from db import DEMO, DB, read
    if not DB.exists():
        print("Run python db.py once to create the demo database.")
        return
    rows = read(DEMO)
    if not rows:
        print("No TripMate reports found. Run python db.py to load the demo.")
        return
    print("Loading MiniLM. The first download needs internet access.")
    model = load()
    # Encode titles once. Each new search only needs one additional vector.
    matrix = encode(model, [title for _, title in rows])
    print(f"Indexed {len(rows)} reports. Vector matrix shape: {matrix.shape}")
    query = EXAMPLE
    while query:
        print(f"\nQuery: {query}")
        show("Keyword matches (Jaccard)", keyword(query, rows))
        show("AI matches (cosine similarity)", semantic(query, rows, model, matrix))
        print("\nCompare the ranks. The two scoring methods use different scales.")
        query = input("Enter a new description, or press Enter to exit: ").strip()


if __name__ == "__main__":
    main()
