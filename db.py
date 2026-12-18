import csv
import sqlite3
from contextlib import closing
from pathlib import Path

DB = Path(__file__).with_name("issues.db")
DEMO = "TripMate (synthetic)"

def replace(repo, rows):
    if not rows:
        raise ValueError("Empty import. Keep the old data.")
    with closing(sqlite3.connect(DB)) as con, con:
        con.execute("""CREATE TABLE IF NOT EXISTS issues (
            repo TEXT NOT NULL, number INTEGER NOT NULL,
            title TEXT NOT NULL, PRIMARY KEY (repo, number))""")
        con.execute("DELETE FROM issues WHERE repo = ?", (repo,))
        con.executemany("INSERT INTO issues VALUES (?, ?, ?)",
                        [(repo, n, title) for n, title in rows])

def read(repo):
    with closing(sqlite3.connect(DB)) as con:
        return con.execute(
            "SELECT number, title FROM issues WHERE repo = ? ORDER BY number",
            (repo,)).fetchall()

def demo():
    with DB.with_name("demo.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = [(int(r["number"]), r["title"]) for r in csv.DictReader(f)]
    replace(DEMO, rows)
    return read(DEMO)


def find_issue(number):
    with closing(sqlite3.connect(DB)) as con:
        result = con.execute(
            "SELECT title FROM issues WHERE repo = ? AND number = ?",
            (DEMO, number)
        ).fetchone()

        if result:
            return result[0]
        else:
            return "Bug not found"


if __name__ == "__main__":
    rows = demo()
    print(len(rows), rows[0])
