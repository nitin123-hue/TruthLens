"""Refresh the local index from the Data Commons ClaimReview feed."""

import argparse
import gzip
import json
import re
import shutil
import sqlite3
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from app.archive import BUNDLE, DB, normalize

FEED = "https://storage.googleapis.com/datacommons-feeds/claimreview/latest/data.json"


def clean(value):
    return " ".join(str(value or "").split())


def records(feed):
    for entry in feed["dataFeedElement"]:
        for review in entry.get("item") or []:
            if not review or review.get("@type") != "ClaimReview":
                continue
            url = clean(review.get("url"))
            try:
                u = urlsplit(url)
                if (
                    u.scheme not in ["http", "https"]
                    or not u.hostname
                    or u.username
                    or re.search(r"[\s\\]", url)
                ):
                    continue
            except ValueError:
                continue
            claim = clean(review.get("claimReviewed"))
            rating = clean((review.get("reviewRating") or {}).get("alternateName"))
            publisher = clean((review.get("author") or {}).get("name")) or u.hostname
            day = clean(review.get("datePublished"))[:10]
            if not 10 <= len(claim) <= 400 or not rating or len(rating) > 80 or len(url) > 2000:
                continue
            yield (normalize(claim), claim, publisher[:120], rating, day, url)


def build(path):
    feed = json.loads(path.read_bytes())
    DB.parent.mkdir(parents=True, exist_ok=True)
    BUNDLE.parent.mkdir(parents=True, exist_ok=True)
    tmp = DB.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    c = sqlite3.connect(tmp)
    try:
        c.executescript("""
        CREATE TABLE meta(updated TEXT, total INTEGER);
        CREATE TABLE reviews(key TEXT,claim TEXT,publisher TEXT,rating TEXT,day TEXT,url TEXT);
        """)
        seen = set()
        for row in records(feed):
            key = (row[0], row[-1])
            if key in seen:
                continue
            seen.add(key)
            c.execute("INSERT INTO reviews VALUES(?,?,?,?,?,?)", row)
        if len(seen) < 1000:
            raise ValueError("Incomplete feed")
        c.execute("INSERT INTO meta VALUES(?,?)", (feed["dateModified"][:10], len(seen)))
        c.execute("CREATE INDEX exact ON reviews(key)")
        c.execute(
            "CREATE VIRTUAL TABLE search USING fts5(claim,content='reviews',content_rowid='rowid',detail=none)"
        )
        c.execute("INSERT INTO search(search) VALUES('rebuild')")
        c.execute("INSERT INTO search(search) VALUES('optimize')")
        c.commit()
        c.execute("VACUUM")
        print("Indexed", len(seen), "reviews on", feed["dateModified"][:10])
    finally:
        c.close()
    bundle_tmp = BUNDLE.with_suffix(".gz.tmp")
    with tmp.open("rb") as db, gzip.open(bundle_tmp, "wb", compresslevel=6) as out:
        shutil.copyfileobj(db, out)
    bundle_tmp.replace(BUNDLE)
    tmp.replace(DB)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path)
    args = parser.parse_args()
    if args.input:
        build(args.input)
    else:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "feed.json"
            with (
                httpx.stream("GET", FEED, timeout=120, follow_redirects=True) as r,
                path.open("wb") as out,
            ):
                r.raise_for_status()
                for chunk in r.iter_bytes():
                    out.write(chunk)
            build(path)
