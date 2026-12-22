import gzip
import os
import re
import shutil
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

BASE = Path(__file__).resolve().parents[1]
BUNDLE = BASE / "data" / "reviews.sqlite3.gz"
DB = Path(os.getenv("TRUTHLENS_HOME", BASE / "instance")).resolve() / "reviews.sqlite3"


def unpack():
    if not BUNDLE.is_file() or DB.exists() and DB.stat().st_mtime_ns >= BUNDLE.stat().st_mtime_ns:
        return
    DB.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with (
            gzip.open(BUNDLE, "rb") as source,
            tempfile.NamedTemporaryFile(dir=DB.parent, delete=False) as out,
        ):
            tmp = Path(out.name)
            shutil.copyfileobj(source, out)
        tmp.replace(DB)
    finally:
        if tmp:
            tmp.unlink(missing_ok=True)


unpack()


def normalize(text):
    return " ".join(text.lower().replace("’", "'").split()).rstrip(".!")


def connect():
    c = sqlite3.connect(DB.as_uri() + "?mode=ro&immutable=1", uri=True)
    c.row_factory = sqlite3.Row
    return c


def stats():
    if not DB.exists():
        return {"updated": "", "total": 0}
    with closing(connect()) as c:
        return dict(c.execute("SELECT * FROM meta").fetchone())


def search(query, limit=12, related=False):
    if not DB.exists():
        return []
    with closing(connect()) as c:
        fields = "r.claim,r.publisher,r.rating,r.day,r.url"
        exact = c.execute(
            f"SELECT {fields} FROM reviews r WHERE key=? ORDER BY day DESC LIMIT ?",
            (normalize(query), limit),
        ).fetchall()
        if exact:
            return [dict(row, exact=True) for row in exact]
        if not query.strip():
            return [
                dict(row, exact=False)
                for row in c.execute(f"SELECT {fields} FROM reviews r LIMIT ?", (limit,))
            ]
        words = list(
            dict.fromkeys(
                w
                for w in re.findall(r"\w+", query.lower())
                if w not in ENGLISH_STOP_WORDS and len(w) > 1
            )
        )[:14]
        if not words:
            return []
        expr = (" OR " if related else " AND ").join('"' + w + '"' for w in words)
        try:
            rows = c.execute(
                f"SELECT {fields} FROM search JOIN reviews r ON search.rowid=r.rowid WHERE search MATCH ? ORDER BY rank LIMIT ?",
                (expr, limit),
            ).fetchall()
        except sqlite3.OperationalError:
            rows = c.execute(
                f"SELECT {fields} FROM reviews r WHERE instr(key,?)>0 LIMIT ?",
                (normalize(query), limit),
            ).fetchall()
        if related:
            minimum = min(3, len(words))
            rows = [
                r
                for r in rows
                if len(set(words) & set(re.findall(r"\w+", r["claim"].lower()))) >= minimum
            ]
        return [dict(row, exact=False) for row in rows]
