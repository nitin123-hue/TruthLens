# TruthLens

**News classification and claim verification** · Python · scikit-learn · FastAPI · React · SQLite

[Run locally](#run-locally) · [Model results](#machine-learning-results) · [Training pipeline](scripts/train.py) · [Evidence search](app/evidence.py) · [Interface](web/src) · [Tests](tests/test_project.py)

I built TruthLens to answer two different questions about a news story. **What evidence supports the claim?** The app searches 88,666 published fact-check records and a small set of attributed references. **What does the writing resemble?** A linear SVM highlights the words and phrases that influenced its prediction. The factual verdict comes from the evidence alone.

![TruthLens analyzer with text, URL and CSV input, an offline archive and example claims](docs/analyzer.png)

## One claim, three outcomes

Paste each sentence into the analyzer with **Live sources** off. A change of date or a single word can change which evidence applies.

| Claim | Local verdict | What happened |
| --- | --- | --- |
| Chandrayaan-3 landed on the Moon on August 23, 2023. | **True** | The statement matches a [reference based on ISRO’s mission report](data/references.json). |
| Chandrayaan-3 landed on the Moon in 2024. | **False** | The reference explicitly covers this incorrect year. |
| Chandrayaan-3 did not land on the Moon on August 23, 2023. | **Insufficient evidence** | The negated wording has no direct match. The local search leaves it unresolved. |

## What the model learned

I compared three classifiers on **59,498 cleaned WELFake articles**. The selected linear SVM reached **95.37% accuracy** on 8,925 held-out articles. On 790 short statements from LIAR, accuracy fell to **44.43%**. That gap is why TruthLens keeps its writing-style score separate from the factual verdict.

| Inside the app | Source |
| --- | --- |
| Clean article text and preserve negation before computing TF-IDF features | [Text preprocessing](app/text.py) · [Training](scripts/train.py) |
| Explain a prediction using the strongest word and phrase contributions | [Classifier](app/classifier.py) · [Metrics](models/metrics.json) |
| Search local reviews and rank related claims by similarity | [SQLite archive](app/archive.py) · [Evidence matching](app/evidence.py) |
| Analyze a URL or a CSV, revisit saved results and export a PDF | [FastAPI routes](app/main.py) · [Reports](app/report.py) · [React views](web/src/Views.jsx) |

## Run locally

```bash
git clone https://github.com/nitin123-hue/TruthLens.git
cd TruthLens
```

The trained model, offline archive and built React interface are included. Local analysis needs no API keys.

### Windows launcher

1. Install 64-bit Python 3.12 if needed. Select **Add Python to PATH** during setup. Python 3.11 and 3.13 are also supported by the launcher.
2. Clone this repository or extract the GitHub ZIP. Open the folder containing **Start-TruthLens.bat**, **run.py** and **requirements.txt**.
3. Double-click **Start-TruthLens.bat**. Allow time on the first run for pip to install dependencies over the internet. Keep the terminal open.
4. Visit [the analyzer](http://127.0.0.1:8000) if your browser doesn't open automatically. Stop with Ctrl+C.

The launcher creates a project-specific virtual environment. Node.js, API keys and the raw training dataset are optional. After installation the local features work offline.

### VS Code and PowerShell

Open the project in VS Code and choose **Terminal → New Terminal**. Run `Get-ChildItem` first. If you see only a nested folder, open it with `cd .\TruthLens-main` or `cd .\TruthLens` as appropriate. Once you see `run.py` and `requirements.txt`, run the following commands.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

On subsequent runs use just the last line.

### macOS and Linux

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

If pip cannot find requirements.txt, check that the terminal is in the folder containing run.py. If port 8000 is busy, set `$env:PORT="8001"` in PowerShell before launching. For the standard port, the [FastAPI documentation](http://127.0.0.1:8000/docs) lets you test requests.

## Explore the workspace

1. Select **Science** under the analyzer, then **Analyze now**. The reference explains why people cannot breathe unaided on Mars. Inspect the separate writing-style prediction.
2. Open **Fact-check archive** and search for **Chandrayaan**. Pick a publisher's review, load it in the analyzer and follow its original link. Check the date and media context. The archive includes several languages. The classifier was trained on English articles.
3. Change a date or add a negation. A similar story is a lead, so the app may return **Insufficient evidence**. Open the linked review to check what the publisher actually assessed.
4. Upload [sample.csv](data/sample.csv) under **Bulk CSV**, export the results, open any report and choose **Save PDF**. Batch processing stays local. Supply a UTF-8 CSV containing a text column and an optional claim column, up to 100 rows and 1 MB.
5. Inspect **History**, **Analytics** and **Model performance**. Changing the classifier in the confusion matrix changes the displayed evaluation only.

## How the decision works

| Component | Input and output |
| --- | --- |
| Article reader | Parses a public HTTP or HTTPS page with Beautiful Soup. Review the extracted text before analysis. A login, bot protection, private address, corporate proxy, JavaScript-only site or page above 2 MB can prevent extraction. Paste text instead. |
| Claim selection | Verifies one statement. Edit it for longer stories. By default the app uses the first line or sentence, capped at 400 characters. Abbreviations can lead to a poor default. |
| Evidence search | Uses 27 attributed reference examples and 88,666 published ClaimReview records in a local SQLite index. The snapshot was built on 22 December 2026. Records can refer to the same claim and include different languages. |
| Matching | Trims whitespace, case and limited punctuation. Only exact matches with supported labels receive a direct rating. Related matches are ranked by text similarity. Disagreement between supported matching ratings yields an unresolved verdict. |
| Optional live analysis | Retrieves additional excerpts and published ratings. Gemini can assess an unresolved claim from retrieved text. The backend checks that each cited quote occurs in its specified excerpt. That check cannot guarantee the interpretation is correct. |
| ML classifier | Uses the entire submitted text, up to 30,000 characters. Shows a calibrated class score and the largest signed TF-IDF contributions. A high score indicates resemblance to a training class. It never determines the evidence verdict. |

An exact publisher rating is tied to the original post and review date. Check the source when the claim mentions “this video”, a photo, an unnamed person or a time-dependent event. TruthLens does not inspect the underlying audiovisual material. Some ratings and languages are shown verbatim without automatic conversion. The five verdicts are True, False, Partially true, Misleading and Insufficient evidence.

## Live verification

Local mode is the default. **Live sources** searches Wikipedia without a key. This can find background information, but Wikipedia snippets alone cannot produce an AI verdict. For current news use **Tavily and Gemini together**. A Google Fact Check key is optional and adds published reviews.

In PowerShell, copy the settings template once and edit the new file.

```powershell
Copy-Item .env.example .env
```

| Setting | Purpose |
| --- | --- |
| TAVILY_API_KEY | [Tavily](https://app.tavily.com/) web search for related articles |
| GEMINI_API_KEY | [Google AI Studio](https://aistudio.google.com/apikey) for evidence-based explanations using retrieved excerpts |
| GEMINI_MODEL | Select a model available to your account that supports generateContent and structured JSON |
| FACT_CHECK_API_KEY | Enable [Fact Check Tools](https://developers.google.com/fact-check/tools/api) in your Google Cloud project and supply its key |
| SEMANTIC_SEARCH | Set to 1 after installing requirements-semantic.txt to rerank candidate excerpts using all-MiniLM-L6-v2 and FAISS instead of TF-IDF |

Restart the server after changing the file. Check **How it works** to see which keys were detected. Detection does not validate quota, billing or provider availability. Live mode sends the selected claim to enabled providers, and sends retrieved excerpts to Gemini if synthesis is needed. Providers may charge for requests. Never commit .env. Avoid confidential information.

Semantic search is optional. It requires a larger Python environment and downloads the embedding model on first use. Retrieval falls back to TF-IDF when the optional model cannot load. The default Docker image omits the optional semantic dependencies.

## Machine learning results

The source WELFake CSV contains 72,134 records. The preprocessing pipeline removed rows missing text or headlines, short bodies, conflicting labels and duplicate normalized titles, opening passages or cleaned documents. This left **59,498 articles**, including 25,511 labeled fake and 33,987 real. The median article length was 414 words. A stratified split with seed 42 provided 41,648 training, 8,925 validation and 8,925 test articles.

The pipeline removes Reuters datelines, links and common source markers. It uses NLTK tokenization, stop-word filtering that keeps key negations, simplemma lemmatization and up to 60,000 word unigrams and bigrams with sublinear TF-IDF. Vocabulary and IDF are fitted only on the training partition. The training script tunes two settings per classifier, selects by validation F1 and fits a sigmoid calibrator on validation scores.

| Test classifier | Accuracy | Fake precision | Fake recall | Fake F1 | ROC AUC |
| --- | ---: | ---: | ---: | ---: | ---: |
| Linear SVM, C=1 | 95.37% | 94.99% | 94.17% | 94.58% | 99.05% |
| Logistic regression, C=5 | 94.87% | 94.29% | 93.70% | 94.00% | 98.92% |
| Multinomial NB, alpha=0.1 | 87.97% | 85.41% | 86.75% | 86.08% | 94.90% |

**Where the classifier struggles**

The split is random, so paraphrases, time periods and publishers may overlap. The model can learn writing style and source bias. On a separate subset of 790 LIAR short statements it scored **44.43% accuracy**, below the 56.84% majority baseline. The external comparison maps true and mostly-true to real, and false and pants-fire to fake. It excludes half-true and barely-true. This is a stress test across different tasks. Neither benchmark evaluates the evidence engine or measures the chance that today's headline is true.

See [metrics.json](models/metrics.json) for all trial scores, class counts and confusion matrices. Read the [model design notes](docs/model-design.md) for the reasoning behind feature selection, calibration and evaluation.

![Model evaluation](docs/performance.png)

## Development and reproducibility

Use the virtual environment's Python for each command. In Windows PowerShell you can replace python with .\.venv\Scripts\python.exe without activating anything.

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m scripts.download --with-liar
python -m scripts.train --with-liar
python -m scripts.verify_model
```

Training is optional and replaces models/classifier.npz and models/metrics.json. Stop the app first. Omit --with-liar from both commands to skip the research-only benchmark. If the download host requires sign-in, obtain the [Kaggle archive](https://www.kaggle.com/datasets/saurabhshahane/fake-news-classification) and save it as data/raw/welfake.zip with WELFake_Dataset.csv at its root. The automated download checks the expected archive digest. Retraining needs several GB of free memory. Only run verify_model against the Joblib file you just produced locally. The app loads numeric model data with pickle disabled.

Run `python -m scripts.reviews` with the server stopped to rebuild the offline archive from the latest Data Commons feed. This downloads about 200 MB and needs SQLite FTS5. The record count will change. If the archive is present but FTS5 is unavailable at runtime, a substring search is used. The initial snapshot is bundled as data/reviews.sqlite3.gz and unpacked under instance on startup.

The user interface is already built. For frontend changes, run the backend with `python -m uvicorn app.main:app --reload`. In a second terminal run the following with Node.js 22.

```bash
cd web
npm ci
npm run dev
```

Run `npm run build` after changes to refresh web/dist for the Python launcher. For Docker, use `docker compose up --build` from the project root. The included configuration binds to localhost and keeps user data in the history volume.

## Privacy and deployment

Accounts use scrypt password hashes and signed HTTP-only cookies. Guest reports stay in their original session and do not transfer to an account. Sessions last seven days. Each workspace retains up to 500 reports. Old guest rows are cleaned at startup. The instance folder contains plaintext submissions, account data and the signing secret. Keep it private. Deleting a report removes it from the active database. No password recovery or email verification service is included.

This is a local portfolio app. Before hosting for other users, enforce HTTPS and secure cookies, configure outbound network restrictions, production rate limits, provider budgets, backups and a retention policy. The API includes per-process limits, and URL fetching validates destinations on each redirect.

## Sources and attribution

- Pawan Kumar Verma, Prateek Agrawal and Radu Prodan, [WELFake](https://doi.org/10.5281/zenodo.4561253), 2021, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The training mirror uses 1 for fake and 0 for real. The training code flips this convention internally. ISOT was explored separately and excluded from the final merge because its headlines overlap extensively with WELFake.
- William Yang Wang, [LIAR](https://aclanthology.org/P17-2067/), ACL 2017. Research-only external evaluation. Raw statements are excluded from the distribution.
- [Data Commons Fact Check Markup Tool feed](https://datacommons.org/factcheck/download), compilation licensed under [CC BY](https://creativecommons.org/licenses/by/4.0/). The included index selects claim and rating metadata, publisher, date and review URL, removes duplicate claim-URL pairs and omits article bodies. Individual publishers retain their rights. The interface links to original reviews.
- [Reference examples](data/references.json) include original summaries with links to ISRO, NASA, BCCI, the United Nations, the Nobel Prize and the International Olympic Committee. Frontend notices are in [docs/licenses](docs/licenses).
