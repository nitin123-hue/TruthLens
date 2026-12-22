import os
import tempfile

import pytest

folder = tempfile.TemporaryDirectory()
os.environ["TRUTHLENS_HOME"] = folder.name


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    from app import main

    main.limits.clear()
    for name in (
        "SEMANTIC_SEARCH",
        "FACT_CHECK_API_KEY",
        "GEMINI_API_KEY",
        "TAVILY_API_KEY",
        "SECURE_COOKIES",
    ):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c
