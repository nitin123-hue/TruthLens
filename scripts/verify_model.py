"""After local training, compare the exported model against its fitted scikit-learn pipeline."""

import joblib
import numpy as np

from app.classifier import classifier
from app.text import clean
from scripts.download import DIR


def verify():
    vec, model, cal = joblib.load(DIR / "training.joblib")
    texts = [
        "The local council approved a new project in the city.",
        "An unexpected result was announced by government officials today.",
        "Breaking news! A shocking article about Washington and elections appeared online.",
    ]
    x = vec.transform(list(map(clean, texts)))
    decision = (
        model.predict_log_proba(x) @ np.array([-1.0, 1.0])
        if not hasattr(model, "decision_function")
        else model.decision_function(x)
    )
    for text, p in zip(texts, cal.predict_proba(decision.reshape(-1, 1))[:, 1]):
        result = classifier().predict(text)
        assert result["label"] == ("Real" if p >= 0.5 else "Fake")
        assert result["confidence"] == round(max(p, 1 - p) * 100, 2)
    print("Export matches the fitted pipeline.")


if __name__ == "__main__":
    verify()
