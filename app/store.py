import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

import jwt
from fastapi import HTTPException, Request, Response

HOME = Path(os.getenv("TRUTHLENS_HOME", Path(__file__).resolve().parents[1] / "instance"))
COOKIE = "truthlens_token"
TTL = 7 * 86400


@contextmanager
def db():
    conn = sqlite3.connect(HOME / "truthlens.sqlite3", timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init():
    HOME.mkdir(exist_ok=True, parents=True)
    with db() as con:
        con.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE NOT NULL,salt BLOB NOT NULL,digest BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY AUTOINCREMENT,owner TEXT NOT NULL,created INTEGER NOT NULL,claim TEXT NOT NULL,verdict TEXT NOT NULL,body TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS by_owner ON reports(owner,id DESC);
        CREATE TABLE IF NOT EXISTS settings(name TEXT PRIMARY KEY,value TEXT NOT NULL);
        """)
        con.execute(
            "INSERT OR IGNORE INTO settings VALUES('secret',?)", (secrets.token_urlsafe(48),)
        )
        con.execute(
            "DELETE FROM reports WHERE owner LIKE 'g-%' AND created<?", (time.time() - TTL,)
        )
        return con.execute("SELECT value FROM settings WHERE name='secret'").fetchone()[0]


def digest(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=2, maxmem=100_000_000)


def issue(response: Response, owner):
    token = jwt.encode({"sub": owner, "exp": int(time.time()) + TTL}, SECRET, algorithm="HS256")
    response.set_cookie(
        COOKIE,
        token,
        max_age=TTL,
        httponly=True,
        samesite="strict",
        secure=os.getenv("SECURE_COOKIES") == "1",
    )


def identity(request: Request, response: Response):
    try:
        return jwt.decode(
            request.cookies.get(COOKIE, ""),
            SECRET,
            algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )["sub"]
    except jwt.InvalidTokenError:
        key = "g-" + secrets.token_hex(20)
        issue(response, key)
        return key


def email_for(owner):
    if owner.startswith("g-"):
        return None
    with db() as con:
        row = con.execute("SELECT email FROM users WHERE id=?", (owner[2:],)).fetchone()
        return row["email"] if row else None


def authenticate(email, password, register):
    if register:
        salt = secrets.token_bytes(16)
        try:
            with db() as con:
                return "u-" + str(
                    con.execute(
                        "INSERT INTO users(email,salt,digest) VALUES(?,?,?)",
                        (email, salt, digest(password, salt)),
                    ).lastrowid
                )
        except sqlite3.IntegrityError:
            raise HTTPException(409, "That email is already registered. Sign in instead.")
    with db() as con:
        row = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    hashed = digest(password, row["salt"] if row else bytes(16))
    if not row or not hmac.compare_digest(hashed, row["digest"]):
        raise HTTPException(401, "Incorrect email or password.")
    return "u-" + str(row["id"])


def save(owner, results):
    with db() as con:
        for report in results:
            cur = con.execute(
                "INSERT INTO reports(owner,created,claim,verdict,body) VALUES(?,?,?,?,?)",
                (
                    owner,
                    report["created"],
                    report["claim"],
                    report["verdict"],
                    json.dumps(report, ensure_ascii=False),
                ),
            )
            report["id"] = cur.lastrowid
        con.execute(
            "DELETE FROM reports WHERE owner=? AND id NOT IN (SELECT id FROM reports WHERE owner=? ORDER BY id DESC LIMIT 500)",
            (owner, owner),
        )


def get(owner, rid):
    with db() as con:
        r = con.execute("SELECT body FROM reports WHERE owner=? AND id=?", (owner, rid)).fetchone()
    if not r:
        raise HTTPException(404, "Report not found in this account.")
    return dict(json.loads(r["body"]), id=rid)


SECRET = init()
