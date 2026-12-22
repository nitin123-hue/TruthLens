# Model design and evaluation

[Back to TruthLens](../README.md) · [Training code](../scripts/train.py) · [Evaluation data](../models/metrics.json)

## Why TF-IDF?

It gives more weight to discriminative words and phrases, downweights common words and works well with sparse linear models. Using bigrams preserves some local context. It does not capture every paraphrase or handle complex reasoning.

## Why a linear SVM?

I compared six parameter settings across three model families. Linear SVM with C=1 had the best fake-class F1 on validation. Its coefficients also allow a feature-level explanation.

## Where does confidence come from?

A separate logistic regression maps the SVM margin to a score using the validation data. The UI reports the larger of the two fitted class probabilities. It is tied to this dataset and its labels.

## How does the training pipeline limit leakage?

I removed repeated normalized titles, opening passages and cleaned articles before splitting, checked that the keys did not overlap, and fitted TF-IDF on the training partition. A time-based or publisher-based split would be a stronger future test.

## Where did the classifier make mistakes?

On the test set, 223 fake articles received the real label and 190 real articles received the fake label. For misinformation screening, the former represent missed fake articles. A false accusation against a genuine publisher is also costly.

## How does retrieval work?

SQLite full-text search finds candidates. TF-IDF or optional Sentence Transformers with FAISS ranks the small candidate set. Only an exact supported rating can be applied directly. In optional live mode, retrieved text can be supplied to Gemini. The server validates citation IDs and exact quote spans. A real quote can still be misinterpreted.

## Why not train on all archived reviews?

They have mixed languages, dates, rating scales and contexts. They are used to find evidence. WELFake is the labeled article-classification dataset.

## What would I evaluate next?

Build a separate evaluation set for evidence retrieval and measure recall at five, abstention, publisher diversity and citation correctness. Evaluate nearby claims with altered dates and negations.
