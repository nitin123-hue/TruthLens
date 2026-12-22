import csv
import time
from collections import defaultdict, deque
from io import StringIO
from threading import Lock
from urllib.parse import urlsplit

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .classifier import METRICS, ROOT, classifier

load_dotenv(ROOT / ".env")
from . import archive, articles, evidence, report, store

app = FastAPI(
    title="TruthLens API",
    version="1.0.0",
    description="English news classification and evidence review. Guest and user sessions use an HTTP-only cookie.",
)
Owner = Depends(store.identity)
limits = defaultdict(deque)
lock = Lock()


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        if origin and urlsplit(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail": "Cross-site request blocked."}, 403)
        if int(request.headers.get("content-length", 0)) > 1_200_000:
            return JSONResponse({"detail": "Upload must be under 1 MB."}, 413)
        path = request.url.path
        if path in ["/api/auth", "/api/analyze", "/api/extract", "/api/batch"]:
            with lock:
                ts = time.monotonic()
                hits = limits[(request.client.host if request.client else "local", path)]
                while hits and hits[0] <= ts - 60:
                    hits.popleft()
                if len(hits) >= (30 if path == "/api/analyze" else 10):
                    return JSONResponse(
                        {"detail": "Too many requests. Try again in one minute."}, 429
                    )
                hits.append(ts)
    res = await call_next(request)
    res.headers["X-Content-Type-Options"] = "nosniff"
    res.headers["X-Frame-Options"] = "DENY"
    res.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):
        res.headers["Cache-Control"] = "no-store"
    return res


class Auth(BaseModel):
    email: str = Field(max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)
    create_account: bool = Field(default=False, alias="register")


class Link(BaseModel):
    url: str = Field(max_length=2048)


class Story(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    text: str = Field(min_length=10, max_length=30000)
    claim: str = Field(default="", max_length=400)
    url: str = Field(default="", max_length=2048)
    live: bool = False


@app.get("/api/status")
def status(owner=Owner):
    return dict(
        email=store.email_for(owner), settings=evidence.settings(), model=METRICS["selected"]
    )


@app.get("/api/metrics")
def metrics():
    return METRICS


@app.get("/api/reviews")
def reviews(q: str = ""):
    return archive.search(q[:400], limit=24)


@app.get("/api/examples")
def examples():
    return [dict(claim=c, publisher=r["publisher"]) for r in evidence.REFS for c in r["claims"]]


@app.post("/api/auth")
def auth(body: Auth, response: Response):
    owner = store.authenticate(body.email.lower(), body.password, body.create_account)
    store.issue(response, owner)
    return {"email": body.email.lower()}


@app.post("/api/logout")
def logout(response: Response):
    response.delete_cookie(store.COOKIE)
    return {"ok": True}


@app.post("/api/extract")
def extract(body: Link):
    return articles.fetch(body.url.strip())


def analyze_story(body):
    claim = body.claim or evidence.focus(body.text)
    if len(claim) < 6 or sum(c.isalpha() for c in claim) < 4:
        raise HTTPException(
            422, "Enter a clear claim or edit the first line to include the headline."
        )
    if body.url and not evidence.domain(body.url):
        raise HTTPException(422, "Invalid source URL.")
    return dict(
        text=body.text,
        url=body.url,
        claim=claim,
        live=body.live,
        created=int(time.time()),
        model=METRICS["selected"],
        ml=classifier().predict(body.text),
        **evidence.check(claim, body.live, body.url),
    )


@app.post("/api/analyze")
def analyze(body: Story, owner=Owner):
    result = analyze_story(body)
    store.save(owner, [result])
    return result


@app.post("/api/batch")
def batch(file: UploadFile, owner=Owner):
    raw = file.file.read(1_000_001)
    if len(raw) > 1_000_000:
        raise HTTPException(413, "CSV exceeds 1 MB.")
    try:
        reader = csv.DictReader(StringIO(raw.decode("utf-8-sig")), strict=True)
        if not reader.fieldnames or "text" not in reader.fieldnames:
            raise HTTPException(422, "Include a column named text in your CSV.")
        rows = []
        for i, row in enumerate(reader, 1):
            if i > 100:
                raise HTTPException(422, "Upload at most 100 rows at a time.")
            if None in row:
                raise HTTPException(422, f"Extra columns in row {i}. Quote text containing commas.")
            try:
                rows.append(Story(text=row["text"], claim=row.get("claim") or ""))
            except ValueError:
                raise HTTPException(
                    422,
                    f"Check data row {i}. Text needs 10–30,000 characters and claim allows up to 400.",
                )
    except (csv.Error, UnicodeError):
        raise HTTPException(422, "Choose a valid UTF-8 CSV file.")
    if not rows:
        raise HTTPException(422, "Your CSV has no data rows.")
    results = [analyze_story(row) for row in rows]
    store.save(owner, results)
    return [{k: r[k] for k in ("id", "claim", "verdict", "ml", "created")} for r in results]


@app.get("/api/history")
def history(owner=Owner):
    with store.db() as con:
        return [
            dict(r)
            for r in con.execute(
                "SELECT id,created,claim,verdict FROM reports WHERE owner=? ORDER BY id DESC",
                (owner,),
            )
        ]


@app.get("/api/history/{rid}")
def detail(rid: int, owner=Owner):
    return store.get(owner, rid)


@app.delete("/api/history/{rid}")
def remove(rid: int, owner=Owner):
    with store.db() as con:
        n = con.execute("DELETE FROM reports WHERE owner=? AND id=?", (owner, rid)).rowcount
    if not n:
        raise HTTPException(404, "Report not found.")
    return {"ok": True}


@app.get("/api/history/{rid}/pdf")
def download(rid: int, owner=Owner):
    return Response(
        report.render(store.get(owner, rid)),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="TruthLens-{rid}.pdf"'},
    )


if (ROOT / "web/dist").is_dir():
    app.mount("/", StaticFiles(directory=ROOT / "web/dist", html=True), name="web")
