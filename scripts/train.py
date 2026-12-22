"""Rebuild the classifier, portable feature weights and evaluation report."""

import argparse
import json
from zipfile import ZipFile

import joblib
import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    precision_recall_fscore_support,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC
from threadpoolctl import threadpool_limits

from app.text import clean
from scripts.download import DIR

SEED = 42
OUT = DIR.parents[1] / "models"


def prepare(file):
    with ZipFile(file) as z:
        rows = pd.read_csv(z.open("WELFake_Dataset.csv"), usecols=["title", "text", "label"])
    assert set(rows.label.unique()) == {0, 1}
    rows["label"] = 1 - rows.label
    stats = {"raw": len(rows), "missing": int(rows.isna().any(axis=1).sum())}
    rows = rows.dropna().copy()
    rows = rows[rows.text.str.split().str.len() >= 40].copy()
    stats["long_enough"] = len(rows)
    rows["headline"] = rows.title.str.lower().str.replace(r"[^a-z0-9]+", "", regex=True)
    rows["lead"] = rows.text.str.lower().str.replace(r"[^a-z0-9]+", "", regex=True).str[:360]
    rows = rows[(rows.headline != "") & (rows.lead != "")].copy()
    conflict = (rows.groupby("headline").label.transform("nunique") > 1) | (
        rows.groupby("lead").label.transform("nunique") > 1
    )
    stats["conflicts"] = int(conflict.sum())
    rows = rows[~conflict].drop_duplicates("headline").drop_duplicates("lead").copy()
    print("Cleaning", len(rows), "articles", flush=True)
    rows["doc"] = (rows.title + "\n" + rows.text).map(clean)
    rows = rows[rows.doc.str.len() > 10].drop_duplicates("doc").copy()
    stats.update(
        kept=len(rows),
        real=int(rows.label.sum()),
        fake=int((rows.label == 0).sum()),
        median_words=int(rows.text.str.split().str.len().median()),
    )
    return rows, stats


def split(rows):
    train, rest = train_test_split(rows, test_size=0.30, random_state=SEED, stratify=rows.label)
    valid, test = train_test_split(rest, test_size=0.5, random_state=SEED, stratify=rest.label)
    for col in ["headline", "lead", "doc"]:
        assert len(set(train[col]) | set(valid[col]) | set(test[col])) == len(rows)
    return train, valid, test


def evaluate(y, prob):
    pred = prob >= 0.5
    p, r, f, _ = precision_recall_fscore_support(
        y, pred, average="binary", pos_label=0, zero_division=0
    )
    return dict(
        n=len(y),
        accuracy=accuracy_score(y, pred),
        precision=float(p),
        recall=float(r),
        f1=float(f),
        auc=roc_auc_score(y, prob),
        matrix=confusion_matrix(y, pred, labels=[0, 1]).tolist(),
    )


def weights(model):
    if isinstance(model, MultinomialNB):
        return model.feature_log_prob_[1] - model.feature_log_prob_[0], float(
            model.class_log_prior_[1] - model.class_log_prior_[0]
        )
    return model.coef_[0], float(model.intercept_[0])


def train_model(include_liar=False):
    rows, stats = prepare(DIR / "welfake.zip")
    train, val, test = split(rows)
    stats.update(train=len(train), validation=len(val), test=len(test))
    vec = TfidfVectorizer(
        ngram_range=(1, 2), min_df=4, max_df=0.95, max_features=60000, sublinear_tf=True
    )
    x = vec.fit_transform(train.doc)
    xv = vec.transform(val.doc)
    print(stats, x.shape, flush=True)
    families = {
        "Logistic regression": [
            LogisticRegression(C=c, max_iter=500, random_state=SEED) for c in (1, 5)
        ],
        "Multinomial NB": [MultinomialNB(alpha=a) for a in (0.1, 1)],
        "Linear SVM": [LinearSVC(C=c, random_state=SEED, max_iter=3000) for c in (0.25, 1)],
    }
    candidates = []
    for name, options in families.items():
        trials = []
        for m in options:
            m.fit(x, train.label)
            w, b = weights(m)
            score = evaluate(val.label, expit(xv @ w + b))["f1"]
            param = "alpha" if hasattr(m, "alpha") else "C"
            trials.append((score, m, f"{param}={getattr(m, param)}"))
        f1, m, param = max(trials, key=lambda t: t[0])
        w, b = weights(m)
        cal = LogisticRegression(C=1, max_iter=500).fit((xv @ w + b).reshape(-1, 1), val.label)
        slope = cal.coef_[0, 0]
        candidates.append(
            (
                dict(name=name, param=param, validation_f1=f1, trials={k: v for v, _, k in trials}),
                m,
                w * slope,
                b * slope + cal.intercept_[0],
                cal,
            )
        )
        print(name, param, f1, flush=True)
    winner = max(candidates, key=lambda item: item[0]["validation_f1"])
    xt = vec.transform(test.doc)
    for info, _, w, b, _ in candidates:
        info.update(evaluate(test.label, expit(xt @ w + b)))
    info, m, w, b, cal = winner
    report = dict(
        dataset="WELFake",
        data=stats,
        features=len(w),
        selected=info["name"],
        models=[c[0] for c in candidates],
        seed=SEED,
    )
    if include_liar:
        with ZipFile(DIR / "liar.zip") as z:
            df = pd.read_csv(z.open("test.tsv"), sep="\t", header=None, usecols=[1, 2])
        df = df[df[1].isin(["pants-fire", "false", "true", "mostly-true"])]
        y = df[1].isin(["true", "mostly-true"]).astype(int)
        report["external"] = evaluate(y, expit(vec.transform(df[2].map(clean)) @ w + b))
        report["external"]["majority"] = float(max(y.mean(), 1 - y.mean()))
    OUT.mkdir(exist_ok=True)
    joblib.dump((vec, m, cal), DIR / "training.joblib", compress=3)
    np.savez_compressed(
        OUT / "classifier.npz",
        terms=vec.get_feature_names_out().astype(str),
        idf=vec.idf_,
        weights=w,
        bias=b,
    )
    (OUT / "metrics.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--with-liar", action="store_true")
    with threadpool_limits(limits=1):
        train_model(p.parse_args().with_liar)
