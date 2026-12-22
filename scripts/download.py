"""Fetch research data without unpacking third-party archives."""

import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

import httpx

FILES = {
    "welfake": (
        "https://www.kaggle.com/api/v1/datasets/download/saurabhshahane/fake-news-classification",
        "249e36ad86b40363db7bea3142a9b70c6ca9f47d69852cf8a13d52c31d3cafab",
    ),
    "isot": (
        "https://api.kaggle.com/v1/datasets/download/clmentbisaillon/fake-and-real-news-dataset",
        "38bf7e046c3a59b2c746c38f2fb74f4603493c6ed9c997f2f2ddb3969705fb42",
    ),
    "liar": (
        "https://sites.cs.ucsb.edu/~william/data/liar_dataset.zip",
        "611c1addad919743dde15822b87a60bfb760d8f85597f25289e34621800654c7",
    ),
}
DIR = Path(__file__).resolve().parents[1] / "data" / "raw"


def download(name):
    DIR.mkdir(parents=True, exist_ok=True)
    path = DIR / (name + ".zip")
    url, digest = FILES[name]
    if not path.exists():
        print("Downloading", name)
        r = httpx.get(url, timeout=120, follow_redirects=True)
        r.raise_for_status()
        if sha256(r.content).hexdigest() != digest:
            raise ValueError(
                f"Unexpected archive. Check source or download manually from {url} and verify it before training."
            )
        path.write_bytes(r.content)
    with ZipFile(path) as z:
        print(path.name, z.namelist())


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "--with-liar", action="store_true", help="Include the research-only external test"
    )
    a = p.parse_args()
    download("welfake")
    if a.with_liar:
        download("liar")
