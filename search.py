import re

def tokens(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))

def top(rows, scores):
    items = [(n, title, float(s))
             for (n, title), s in zip(rows, scores, strict=True)]
    return sorted(items, key=lambda x: (-x[2], x[0]))[:3]

def keyword(query, rows):
    q = tokens(query)
    scores = []
    for _, title in rows:
        t = tokens(title)
        scores.append(len(q & t) / max(1, len(q | t)))
    return [item for item in top(rows, scores) if item[2] > 0]

if __name__ == "__main__":
    from db import demo

    query = input("Enter your bug description: ")

    results = keyword(query, demo())

    if not results:
        print("No matching bugs found.")

    for number, title, score in results:
        print(f"Bug ID: {number}")
        print(f"Description: {title}")
        print(f"Similarity: {score:.3f}")
        print("------------------------")
