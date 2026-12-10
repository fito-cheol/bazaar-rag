#!/usr/bin/env python3
"""Search The Bazaar RAG index (SQLite FTS5 / BM25).

Usage:
    python3 scripts/search.py "Vanessa Anchor" [--top 5] [--db PATH]

Output: ranked chunks with source + heading, so answers can cite them.
Query syntax: FTS5. Plain words are AND-ed loosely via BM25; use quotes
for phrases, e.g. "Pyg's Gym". Korean + English both work (unicode61).
"""
import argparse
import pathlib
import sqlite3
import sys

DEFAULT_DB = pathlib.Path(__file__).resolve().parent.parent / "index" / "bazaar.db"


def fts_query(q: str) -> str:
    q = q.strip()
    if not q:
        return ""
    # FTS5 breaks on apostrophes (Pyg's), periods (20.2), and other
    # punctuation. Sanitize first: keep letters/digits/Korean + spaces,
    # drop the rest. "Pyg's Gym" -> "Pyg Gym", "20.2" -> "20 2".
    import re
    q = re.sub(r"[^\w\s가-힣]", " ", q, flags=re.UNICODE)
    q = re.sub(r"\s+", " ", q).strip()
    if not q:
        return ""
    # OR-leaning query for recall; BM25 ranks the best matches first.
    terms = q.split()
    # Quote each term so FTS treats it as a literal token.
    quoted = [f'"{t}"' for t in terms]
    return " OR ".join(quoted)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query", nargs="+", help="search terms")
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--db", default=str(DEFAULT_DB))
    args = ap.parse_args()

    q_raw = " ".join(args.query)
    db_path = pathlib.Path(args.db)
    if not db_path.exists():
        print(f"index not found: {db_path}\nRun: python3 scripts/build_index.py", file=sys.stderr)
        return 1

    con = sqlite3.connect(str(db_path))
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    fq = fts_query(q_raw)
    try:
        rows = cur.execute(
            """
            SELECT source, heading, body, rank
            FROM docs
            WHERE docs MATCH ?
            ORDER BY rank
            LIMIT ?
            """,
            (fq, args.top),
        ).fetchall()
    except sqlite3.OperationalError as e:
        print(f"query error ({e}); try simpler terms, e.g. single words", file=sys.stderr)
        return 1

    if not rows:
        print(f"No results for: {q_raw}")
        print("Try broader terms (hero name, item name, or keyword like Burn / Freeze).")
        return 0

    print(f"Query: {q_raw}  |  top {len(rows)}  |  db: {db_path.name}\n")
    for i, r in enumerate(rows, 1):
        body = r["body"].replace("\n", " ").strip()
        if len(body) > 800:
            body = body[:800] + " …"
        print(f"[{i}] {r['source']}  —  {r['heading']}  (rank {r['rank']:.2f})")
        print(f"    {body}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
