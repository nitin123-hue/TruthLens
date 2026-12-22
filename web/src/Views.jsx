import React, { useState, useEffect } from "react";
import {
  ArrowLeft,
  ArrowRight,
  ExternalLink,
  Download,
  Trash2,
  ChevronRight,
  Search,
  History,
  BookOpen,
} from "lucide-react";
import { api, Badge, verdicts, percent, date, Spin, saveCSV } from "./lib";

export function Result({ r, back, guide }) {
  const ml = r.ml;
  return (
    <>
      <div className="between mb-6">
        <button className="link" onClick={back}>
          <ArrowLeft />
          Back
        </button>
        <a href={"/api/history/" + r.id + "/pdf"} className="secondary">
          <Download />
          Save PDF
        </a>
      </div>
      <div className="card pad">
        <div className="between gap-2 flex-wrap">
          <Badge value={r.verdict} />
          <small>{date(r.created)}</small>
        </div>
        <h2 className="mt-4 text-xl">{r.claim}</h2>
        <p className="mt-2">{r.reason}</p>
        <div className="byline">
          {r.method} <span>·</span>{" "}
          {r.live ? "Live lookup requested" : "Local references"}{" "}
          {r.url && (
            <a className="link" href={r.url} target="_blank" rel="noreferrer">
              Original article <ExternalLink />
            </a>
          )}
        </div>
        {r.method === "AI assessment" && (
          <p className="notice">
            AI can misinterpret sources. Read the cited excerpts before relying
            on this assessment.
          </p>
        )}
        {r.notes.map((n) => (
          <p key={n} className="notice">
            {n}
          </p>
        ))}
        {r.text !== r.claim && (
          <details>
            <summary>Submitted text · {ml.words} words</summary>
            <p className="whitespace-pre-wrap">{r.text}</p>
          </details>
        )}
      </div>
      <div className="resultgrid">
        <div className="card pad">
          <h2>
            Evidence <small>({r.sources.length})</small>
          </h2>
          {!r.sources.length && (
            <div className="py-6">
              <BookOpen className="mb-3 muted" />
              <p>
                No matching sources were found. Try a precise statement with
                names and a date, or enable live sources.
              </p>
              <button className="link mt-4" onClick={guide}>
                How to add sources <ArrowRight />
              </button>
            </div>
          )}
          {r.sources.map((s, i) => (
            <div key={i} className="source">
              <div className="flex gap-2 items-center">
                <small>
                  {s.cited ? "CITED" : "RELATED"} · {s.kind}
                </small>
              </div>
              <a target="_blank" rel="noreferrer" href={s.url}>
                {s.publisher} — {s.title} <ExternalLink size={14} />
              </a>
              <p>{s.summary}</p>
              {s.quote && <blockquote>“{s.quote}”</blockquote>}
            </div>
          ))}
        </div>
        <div className="card pad self-start">
          <h2>Writing style</h2>
          <p className="mt-2">
            {r.model} · {ml.words} words
          </p>
          {ml.confidence !== null ? (
            <>
              <div className="between mt-5">
                <b>{ml.label} class</b>
                <b>{ml.confidence}%</b>
              </div>
              <div className="track">
                <span style={{ width: ml.confidence + "%" }} />
              </div>
              <small>Model confidence, not probability of truth.</small>
              {ml.limited && (
                <p className="notice">
                  Limited text signal. This model was trained on full news
                  articles and performs poorly on short claims.
                </p>
              )}
              {ml.terms.length > 0 && (
                <>
                  <h3 className="mt-5">Influential terms</h3>
                  <p>Each feature shifts the score toward a training label.</p>
                  {["Fake", "Real"].map(
                    (d) =>
                      ml.terms.some((t) => t.direction === d) && (
                        <div key={d} className="mt-4">
                          <small>Toward {d}</small>
                          <div className="flex gap-1 flex-wrap mt-2">
                            {ml.terms
                              .filter((t) => t.direction === d)
                              .map((t) => (
                                <span
                                  key={t.word}
                                  className={"term " + d}
                                  title={"Logit contribution " + t.effect}
                                >
                                  {t.word}
                                </span>
                              ))}
                          </div>
                        </div>
                      ),
                  )}
                </>
              )}
            </>
          ) : (
            <p className="notice">
              No matching English features. The classifier did not assign a
              label.
            </p>
          )}
        </div>
      </div>
    </>
  );
}

export function HistoryView({ analytics, open, start }) {
  const [rows, setRows] = useState(null),
    [error, setError] = useState(""),
    [q, setQ] = useState(""),
    [filter, setFilter] = useState("");
  useEffect(() => {
    api("history")
      .then(setRows)
      .catch((e) => setError(e.message));
  }, []);
  if (error) return <p className="error">{error}</p>;
  if (!rows) return <Spin />;
  const list = rows.filter(
    (r) =>
      (!filter || r.verdict === filter) &&
      r.claim.toLowerCase().includes(q.toLowerCase()),
  );
  async function remove(id) {
    if (window.confirm("Permanently delete this report?")) {
      try {
        await api("history/" + id, undefined, "DELETE");
        setRows(rows.filter((r) => r.id !== id));
      } catch (e) {
        setError(e.message);
      }
    }
  }
  return (
    <>
      <h1>{analytics ? "Analytics" : "History"}</h1>
      <p>
        {analytics
          ? "Evidence verdicts across your saved reports."
          : "Your latest 500 analyses in this workspace."}
      </p>
      {!rows.length ? (
        <div className="card empty">
          <History />
          <h2>No reports yet</h2>
          <p>Analyze a story to see it here.</p>
          <button className="primary" onClick={start}>
            New analysis <ArrowRight />
          </button>
        </div>
      ) : (
        <>
          {analytics && (
            <section className="card pad">
              <div className="between">
                <h2>Verdict breakdown</h2>
                <b>{rows.length} total</b>
              </div>
              {verdicts.map((v, i) => {
                const count = rows.filter((r) => r.verdict === v).length;
                return (
                  <button
                    className="distribution"
                    key={v}
                    onClick={() => setFilter(filter === v ? "" : v)}
                  >
                    <Badge value={v} />
                    <div className="track">
                      <span
                        className={"bar" + i}
                        style={{ width: (100 * count) / rows.length + "%" }}
                      />
                    </div>
                    <b>{count}</b>
                  </button>
                );
              })}
              <small>Choose a verdict to filter the reports below.</small>
            </section>
          )}
          <section className="filters">
            <input
              type="search"
              placeholder="Search claims…"
              aria-label="Search claims"
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
            <select
              aria-label="Filter by verdict"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            >
              <option value="">All verdicts</option>
              {verdicts.map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
            <button
              className="secondary"
              disabled={!list.length}
              onClick={() =>
                saveCSV(
                  ["claim", "verdict", "date"],
                  list.map((r) => [r.claim, r.verdict, date(r.created)]),
                  "truthlens-history",
                )
              }
            >
              <Download />
              CSV
            </button>
          </section>
          <div className="card">
            {!list.length && <p className="p-6">No matching reports.</p>}
            {list.map((r) => (
              <div className="historyrow" key={r.id}>
                <button className="row" onClick={() => open(r.id)}>
                  <span>
                    {r.claim}
                    <small className="block mt-1">{date(r.created)}</small>
                  </span>
                  <Badge value={r.verdict} />
                  <ChevronRight size={16} />
                </button>
                <button
                  className="icon mr-3"
                  aria-label="Delete report"
                  onClick={() => remove(r.id)}
                >
                  <Trash2 size={16} />
                </button>
              </div>
            ))}
          </div>
        </>
      )}
    </>
  );
}

export function Models() {
  const [m, setM] = useState(null),
    [selected, choose] = useState(""),
    [error, setError] = useState("");
  useEffect(() => {
    api("metrics")
      .then((data) => {
        setM(data);
        choose(data.selected);
      })
      .catch((e) => setError(e.message));
  }, []);
  if (error) return <p className="error">{error}</p>;
  if (!m) return <Spin />;
  const model = m.models.find((d) => d.name === selected);
  const fmt = (n) => n.toLocaleString("en-US");
  return (
    <>
      <h1>Model performance</h1>
      <p>
        WELFake news dataset · {fmt(m.features)} TF-IDF features · Seed {m.seed}
      </p>
      <div className="examples stats">
        {[
          ["Training articles", m.data.train],
          ["Validation articles", m.data.validation],
          ["Held-out articles", m.data.test],
        ].map(([k, n]) => (
          <div className="card pad" key={k}>
            <p>{k}</p>
            <strong>{fmt(n)}</strong>
          </div>
        ))}
      </div>
      <section className="card pad">
        <h2>Classifier comparison</h2>
        <p className="my-2">
          Selected by validation F1. Test metrics treat Fake as the positive
          class.
        </p>
        <div className="overflow-x-auto">
          <table>
            <thead>
              <tr>
                {[
                  "Classifier",
                  "Accuracy",
                  "Precision",
                  "Recall",
                  "F1",
                  "ROC AUC",
                ].map((v) => (
                  <th key={v}>{v}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {m.models.map((d) => (
                <tr key={d.name}>
                  <td>
                    {d.name}{" "}
                    {d.name === m.selected && (
                      <small className="block accent">Deployed</small>
                    )}
                  </td>
                  {["accuracy", "precision", "recall", "f1", "auc"].map((k) => (
                    <td key={k}>{percent(d[k])}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <details>
          <summary>Dataset preparation and split</summary>
          <p>
            Of {fmt(m.data.raw)} articles, {fmt(m.data.long_enough)} had at
            least 40 body words. Removing conflicting records and duplicate
            headlines, opening passages and cleaned texts left{" "}
            {fmt(m.data.kept)} articles ({fmt(m.data.fake)} fake,{" "}
            {fmt(m.data.real)} real). We fitted the vocabulary on training
            articles alone, then tuned two settings per model and calibrated on
            validation data.
          </p>
        </details>
      </section>
      <div className="resultgrid">
        <div className="card pad">
          <h2>Confusion matrix</h2>
          <select
            className="my-4 w-full"
            aria-label="Model"
            value={selected}
            onChange={(e) => choose(e.target.value)}
          >
            {m.models.map((d) => (
              <option key={d.name}>{d.name}</option>
            ))}
          </select>
          <small>
            {model.param} · Validation F1 {percent(model.validation_f1)}
          </small>
          <table className="matrix">
            <thead>
              <tr>
                <th>Actual ↓</th>
                <th>Pred. Fake</th>
                <th>Pred. Real</th>
              </tr>
            </thead>
            <tbody>
              {model.matrix.map((row, i) => (
                <tr key={i}>
                  <th>{i ? "Real" : "Fake"}</th>
                  {row.map((n, j) => (
                    <td className={i === j ? "correct" : ""} key={j}>
                      {fmt(n)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="card pad">
          <h2>Beyond the dataset</h2>
          {m.external && (
            <>
              <strong className="mt-3 block">
                {percent(m.external.accuracy)}
              </strong>
              <p>
                {m.selected} accuracy on {m.external.n} short LIAR test claims.
                Predicting the majority class alone scores{" "}
                {percent(m.external.majority)}.
              </p>
            </>
          )}
          <p className="mt-4">
            WELFake combines several sources. Models can learn a publisher’s
            style. This makes its test score a poor estimate of fact-checking
            ability.
          </p>
          <p className="notice">
            Evidence verdicts never use the classifier score.
          </p>
        </div>
      </div>
    </>
  );
}

export function ReviewSearch({ config, start }) {
  const [q, setQ] = useState(""),
    [rows, setRows] = useState([]),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  async function search(value) {
    setBusy(true);
    setError("");
    try {
      setRows(await api("reviews?q=" + encodeURIComponent(value)));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    search("");
  }, []);
  return (
    <>
      <h1>Fact-check archive</h1>
      <p>
        {config.archive.total.toLocaleString("en-US")} published reviews · Data
        Commons snapshot from {config.archive.updated}
      </p>
      <form
        className="filters"
        onSubmit={(e) => {
          e.preventDefault();
          search(q);
        }}
      >
        <input
          aria-label="Search reviews"
          type="search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          maxLength={400}
          placeholder="Search keywords, e.g. Chandrayaan or cricket"
        />
        <button className="primary" disabled={busy}>
          {busy ? <Spin /> : <Search size={17} />} Search
        </button>
      </form>
      <p className="mb-5 text-sm">
        Showing up to 24 matches in their original languages. Each rating
        belongs to the linked publisher and applies to the original claim in
        context.
      </p>
      {error && <p className="error">{error}</p>}
      {!busy && !rows.length && (
        <p className="card pad">No matches found. Try fewer keywords.</p>
      )}
      {rows.map((r, i) => (
        <article className="card pad mb-4" key={r.url + i}>
          <div className="between gap-3 flex-wrap">
            <b>{r.publisher}</b>
            <small>{r.day}</small>
          </div>
          <div className="mt-3 mb-3" dir="auto">
            {r.claim}
          </div>
          <p className="mb-4 text-sm">
            Publisher rating · <b>{r.rating}</b>
          </p>
          <div className="between gap-3 flex-wrap">
            <a className="link" href={r.url} rel="noreferrer" target="_blank">
              Read fact-check <ExternalLink />
            </a>
            <button className="link" onClick={() => start(r.claim)}>
              Load in analyzer <ArrowRight />
            </button>
          </div>
        </article>
      ))}
    </>
  );
}
