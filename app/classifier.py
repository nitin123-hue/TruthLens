import json
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.special import expit
from sklearn.feature_extraction.text import TfidfVectorizer

from .text import clean

ROOT = Path(__file__).resolve().parents[1]
METRICS = json.loads((ROOT / "models/metrics.json").read_text())


class Classifier:
    def __init__(self):
        with np.load(ROOT / "models/classifier.npz", allow_pickle=False) as z:
            self.terms = z["terms"]
            self.w = z["weights"]
            self.bias = float(z["bias"])
            self.vec = TfidfVectorizer(
                vocabulary={str(t): i for i, t in enumerate(self.terms)},
                ngram_range=(1, 2),
                sublinear_tf=True,
            )
            self.vec.idf_ = z["idf"]

    def predict(self, text):
        x = self.vec.transform([clean(text)]).tocsr()
        count = len(text.split())
        if not x.nnz:
            return dict(label="Unscored", confidence=None, terms=[], words=count, limited=True)
        impact = x.data * self.w[x.indices]
        prob = float(expit(impact.sum() + self.bias))
        terms = [
            dict(
                word=str(self.terms[x.indices[i]]),
                direction="Real" if impact[i] > 0 else "Fake",
                effect=round(float(impact[i]), 3),
            )
            for i in np.argsort(-np.abs(impact))[:8]
            if abs(impact[i]) > 0.001
        ]
        return dict(
            label="Real" if prob >= 0.5 else "Fake",
            confidence=round(max(prob, 1 - prob) * 100, 2),
            terms=terms,
            words=count,
            limited=count < 40 or x.nnz < 12,
        )


@lru_cache
def classifier():
    return Classifier()
