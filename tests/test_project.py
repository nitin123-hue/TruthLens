import json
import socket

import httpx
import pytest
from fastapi import HTTPException

from app import archive, articles, evidence
from app.classifier import METRICS, classifier
from app.text import clean


def test_model_report():
    m = METRICS
    assert m["dataset"] == "WELFake"
    d = m["data"]
    assert d["train"] + d["validation"] + d["test"] == d["kept"]
    assert max(m["models"], key=lambda row: row["validation_f1"])["name"] == m["selected"]
    for row in m["models"]:
        a, b = row["matrix"]
        assert sum(a + b) == d["test"]
        assert (a[0] + b[1]) / d["test"] == pytest.approx(row["accuracy"])
    assert classifier().predict("1234 !!!")["confidence"] is None
    r = classifier().predict("The government announced tax cuts for workers today.")
    assert 50 <= r["confidence"] <= 100 and r["terms"]
    assert "reuters" not in clean(
        "WASHINGTON (Reuters) - Federal officials released the statement."
    )


def test_examples_and_negation():
    for ref in evidence.REFS:
        for text, expected in ref["claims"].items():
            result = evidence.check(text)
            assert result["verdict"] == expected
            assert any(s.get("cited") for s in result["sources"])
    assert (
        evidence.check("Chandrayaan-3 did not land on the Moon on August 23, 2023.")["verdict"]
        == evidence.UNKNOWN
    )


def test_archive_builder(tmp_path, monkeypatch):
    from scripts import reviews

    database = tmp_path / "instance" / "reviews.sqlite3"
    bundle = tmp_path / "data" / "reviews.sqlite3.gz"
    for module in (reviews, archive):
        monkeypatch.setattr(module, "DB", database)
        monkeypatch.setattr(module, "BUNDLE", bundle)
    assert archive.stats()["total"] == 0
    assert archive.search("example") == []
    records = [
        {"item": [{
            "@type": "ClaimReview",
            "url": f"https://example.org/{i}",
            "claimReviewed": f"Example statement number {i}",
            "reviewRating": {"alternateName": "False"},
        }]}
        for i in range(1000)
    ]
    feed = tmp_path / "feed.json"
    feed.write_text(json.dumps({"dateModified": "2026-12-22", "dataFeedElement": records}))
    reviews.build(feed)
    assert archive.stats()["total"] == 1000
    database.unlink()
    archive.unpack()
    match = archive.search("Example statement number 34")[0]
    assert match["exact"] and match["url"] == "https://example.org/34"


@pytest.mark.skipif(not archive.BUNDLE.exists(), reason="Run python -m scripts.reviews for the full archive test")
def test_archive():
    assert archive.stats()["total"] > 80000
    rows = archive.search("Chandrayaan")
    assert rows
    match = next(r for r in rows if r["rating"].lower() == "false")
    assert evidence.check(match["claim"])["method"] == "Published review"
    assert archive.search('"" ; - + *') == []


def test_grade_independent_of_style(client):
    r = client.post(
        "/api/analyze",
        json={
            "text": "The senate said a tax proposal would be announced on Friday. " * 10,
            "claim": "Humans can breathe on Mars.",
        },
    ).json()
    assert r["verdict"] == "False" and r["ml"]["words"] > 90
    assert client.get(f"/api/history/{r['id']}/pdf").content.startswith(b"%PDF")
    assert client.get("/api/history").json()[0]["id"] == r["id"]
    assert client.delete(f"/api/history/{r['id']}").status_code == 200
    assert not client.get("/api/history").json()


def test_accounts(client):
    auth = {"email": "local@example.org", "password": "test pass 192"}
    assert client.post("/api/auth", json=dict(auth, register=True)).status_code == 200
    assert client.post("/api/auth", json=dict(auth, register=True)).status_code == 409
    rid = client.post(
        "/api/analyze", json={"text": "An unknown city council meeting is scheduled tomorrow."}
    ).json()["id"]
    client.post("/api/logout")
    assert client.get(f"/api/history/{rid}").status_code == 404
    assert client.get(f"/api/history/{rid}/pdf").status_code == 404
    assert client.delete(f"/api/history/{rid}").status_code == 404
    assert client.post("/api/auth", json=dict(auth, password="wrong-one")).status_code == 401
    assert client.post("/api/auth", json=auth).status_code == 200
    assert client.get(f"/api/history/{rid}").status_code == 200


def test_csv_atomic(client):
    for invalid in [
        b"nope\nhello",
        b"text\nThe Moon reflects sunlight.\na",
        b"text\n" + 101 * b"hello folks\n",
        b"text\n\xff",
    ]:
        assert client.post("/api/batch", files={"file": ("test.csv", invalid)}).status_code == 422
    assert client.get("/api/history").json() == []
    data = b"text\nHumans can breathe on Mars.\nThe Moon reflects sunlight.\n"
    assert [
        r["verdict"] for r in client.post("/api/batch", files={"file": ("test.csv", data)}).json()
    ] == ["False", "True"]


def test_bad_inputs(client):
    assert client.post("/api/analyze", json={"text": "  "}).status_code == 422
    assert client.post("/api/analyze", json={"text": "a" * 30001}).status_code == 422
    assert (
        client.post("/api/logout", headers={"origin": "https://other.invalid"}).status_code == 403
    )
    assert client.get("/api/metrics").json()["selected"] == METRICS["selected"]
    assert client.get("/").status_code == 200


@pytest.mark.parametrize(
    "u",
    [
        "file:///etc/passwd",
        "https://name@domain.com",
        "http://127.0.0.1",
        "https://[::1]/",
        "http://169.254.169.254/",
        "https://a.example:4433",
    ],
)
def test_url_rules(u):
    with pytest.raises(HTTPException):
        articles.public_target(u)


def test_rechecks_redirect(monkeypatch):
    class Redirect:
        status = 302
        headers = {"Location": "http://127.0.0.1/"}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, *a, **k: [
            (2, 1, 6, "", ("93.184.216.34" if host == "example.com" else host, 80))
        ],
    )
    monkeypatch.setattr(articles.urllib3.HTTPConnectionPool, "urlopen", lambda *a, **k: Redirect())
    with pytest.raises(HTTPException):
        articles.fetch("http://example.com/test")


def test_article_extract(monkeypatch, client):
    class Page:
        status = 200
        headers = {"Content-Type": "text/html"}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def stream(self, *a, **k):
            yield (
                b"<article><h1>New research on cars</h1><nav>junk</nav><p>"
                + b"More stories on vehicles. " * 10
                + b"</p></article>"
            )

    monkeypatch.setattr(
        socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("93.184.216.34", 443))]
    )
    monkeypatch.setattr(articles.urllib3.HTTPSConnectionPool, "urlopen", lambda *a, **k: Page())
    r = client.post("/api/extract", json={"url": "https://example.com/abc"}).json()
    assert "junk" not in r["text"] and r["text"].startswith("New research")


def test_conflict_and_provider_outage(monkeypatch):
    monkeypatch.setenv("FACT_CHECK_API_KEY", "demo")
    monkeypatch.setattr(evidence, "wiki", lambda q: 1 / 0)
    monkeypatch.setattr(
        evidence,
        "google",
        lambda q: [
            evidence.item(
                "Review",
                "Claim comparison",
                "https://example.org/x",
                "Fact check",
                exact=True,
                rating="True",
            )
        ],
    )
    r = evidence.check("Humans can breathe on Mars.", True)
    assert r["notes"] and r["verdict"] == evidence.UNKNOWN


def test_retrieval_and_quote_guard(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "mock")
    monkeypatch.setenv("TAVILY_API_KEY", "mock")
    monkeypatch.setattr(evidence, "wiki", lambda q: [])
    claim = "Lake Utopia recorded a new depth this year."
    quote = "Lake Utopia recorded a new depth of 54 metres this year."
    result = {
        "verdict": "True",
        "reason": "Local records support the new depth figure.",
        "citations": [{"id": 1, "quote": quote}],
    }

    def post(url, **kwargs):
        if "tavily" in url:
            body = {
                "results": [
                    {"title": "Lake Utopia", "url": "https://example.org/depth", "content": quote}
                ]
            }
        else:
            body = {"candidates": [{"content": {"parts": [{"text": json.dumps(result)}]}}]}
        return httpx.Response(200, json=body, request=httpx.Request("POST", url))

    monkeypatch.setattr(evidence.httpx, "post", post)
    assert evidence.check(claim, True)["verdict"] == "True"
    result["citations"][0]["quote"] = "This text was invented."
    assert evidence.check(claim, True)["verdict"] == evidence.UNKNOWN
