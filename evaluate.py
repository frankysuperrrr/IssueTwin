"""Run python evaluate.py to reproduce the table and export per-query ranks."""
import csv
from pathlib import Path

from compare import CASES, EXAMPLES, csv_results, evaluate, summary
from semantic import encode, load

ROOT = Path(__file__).resolve().parent


def main():
    # The frozen CSV keeps a user's changing GitHub cache out of the experiment.
    with (ROOT / "demo.csv").open(encoding="utf-8-sig", newline="") as fp:
        rows = [(int(row["number"]), row["title"]) for row in csv.DictReader(fp)]
    if len(rows) != len(dict(rows)):
        raise ValueError("Duplicate issue numbers in demo.csv")
    examples = {num for _, num in EXAMPLES.values()}
    if examples.intersection(CASES):
        raise ValueError("Example targets must be separate from test targets.")
    model = load()
    matrix = encode(model, [title for _, title in rows])
    records = evaluate(rows, model, matrix)
    print(f"{len(rows)} synthetic issues | {len(records)} labeled queries | {matrix.shape[1]} dimensions")
    for result in summary(records):
        print(f"{result['Method']:10}  Hit@1 {result['Hit@1']:14} Hit@5 {result['Hit@5']}")
    (ROOT / "ranks.csv").write_text(csv_results(records), encoding="utf-8", newline="")
    print("Saved ranks.csv. A blank cell means the target was not ranked.")


if __name__ == "__main__":
    main()
