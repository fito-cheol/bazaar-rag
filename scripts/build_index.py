#!/usr/bin/env python3
"""Build SQLite FTS5 index from sources/*.md for The Bazaar RAG.

Usage:
    python3 scripts/build_index.py [--sources DIR] [--db PATH]

Chunks: split by markdown headings, then by paragraphs, max ~1200 chars
with ~150 char overlap at paragraph boundaries. Keeps source file + heading.
"""
import argparse
import pathlib
import re
import sqlite3
import sys

DEFAULT_SOURCES = pathlib.Path(__file__).resolve().parent.parent / "sources"
DEFAULT_DB = pathlib.Path(__file__).resolve().parent.parent / "index" / "bazaar.db"

CHUNK_MAX = 1200


def split_chunks(text: str):
    """Yield (heading, chunk_text). Heading tracking is simple: last ## line."""
    heading = ""
    buf = ""
    # Split keeping headings
    lines = text.splitlines()
    chunks = []
    for line in lines:
        m = re.match(r"^(#{1,3})\s+(.*)", line)
        if m:
            if buf.strip():
                chunks.append((heading, buf.strip()))
                buf = ""
            heading = m.group(2).strip()
            # keep heading line in buffer too so chunk is self-contained
            buf += line + "\n"
            continue
        buf += line + "\n"
        if len(buf) >= CHUNK_MAX:
            # break at paragraph boundary if possible
            chunks.append((heading, buf.strip()))
            buf = ""
    if buf.strip():
        chunks.append((heading, buf.strip()))
    # Further split over-long chunks by paragraph
    out = []
    for h, c in chunks:
        if len(c) <= CHUNK_MAX:
            out.append((h, c))
            continue
        paras = c.split("\n\n")
        cur = ""
        for p in paras:
            if len(cur) + len(p) + 2 > CHUNK_MAX and cur:
                out.append((h, cur.strip()))
                cur = p
            else:
                cur = (cur + "\n\n" + p).strip() if cur else p
        if cur.strip():
            out.append((h, cur.strip()))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", default=str(DEFAULT_SOURCES))
    ap.add_argument("--db", default=str(DEFAULT_DB))
    args = ap.parse_args()

    src_dir = pathlib.Path(args.sources)
    db_path = pathlib.Path(args.db)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    if db_path.exists():
        db_path.unlink()

    con = sqlite3.connect(str(db_path))
    cur = con.cursor()
    # FTS5 with BM25 ranking built-in. Use unicode61 tokenizer for English+Korean mix.
    cur.execute("""
        CREATE VIRTUAL TABLE docs USING fts5(
            source, heading, body,
            tokenize='unicode61 remove_diacritics 1'
        )
    """)
    cur.execute("CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT)")

    files = sorted(src_dir.glob("*.md"))
    total_chunks = 0
    for f in files:
        text = f.read_text(encoding="utf-8", errors="ignore")
        # First H1 as doc title
        title_m = re.search(r"^#\s+(.*)", text, re.M)
        title = title_m.group(1).strip() if title_m else f.name
        for heading, chunk in split_chunks(text):
            cur.execute(
                "INSERT INTO docs(source, heading, body) VALUES (?, ?, ?)",
                (f"{f.name} :: {title}", heading, chunk),
            )
            total_chunks += 1

    cur.execute("INSERT INTO meta VALUES (?, ?)", ("chunk_count", str(total_chunks)))
    cur.execute("INSERT INTO meta VALUES (?, ?)", ("source_files", str(len(files))))
    con.commit()
    # optimize FTS index
    cur.execute("INSERT INTO docs(docs) VALUES('optimize')")
    con.commit()
    con.close()
    print(f"indexed {total_chunks} chunks from {len(files)} files -> {db_path}")
    for f in files:
        print(f"  - {f.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
