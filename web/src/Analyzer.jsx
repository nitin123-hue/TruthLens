import React, { useState, useRef } from "react";
import {
  FileText,
  Link2,
  Files,
  Globe2,
  ArrowRight,
  Rocket,
  Orbit,
  Trophy,
  ArrowUpRight,
  UploadCloud,
  Download,
  Info,
} from "lucide-react";
import { api, Spin, Badge, saveCSV, Modal } from "./lib";
const tabs = [
  ["Text", FileText],
  ["Article URL", Link2],
  ["Bulk CSV", Files],
];
const samples = [
  ["Space", Rocket, "India's Chandrayaan-3 landed on the Moon in August 2023."],
  ["Science", Orbit, "Humans can breathe on Mars without oxygen equipment."],
  ["Sports", Trophy, "India won the 2024 men's T20 World Cup by seven runs."],
];
export function Analyzer({ onResult, open, config, guide, initial }) {
  const [mode, setMode] = useState(0),
    [text, setText] = useState(initial),
    [url, setUrl] = useState(""),
    [source, setSource] = useState(""),
    [claim, setClaim] = useState(initial),
    [live, setLive] = useState(false),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(""),
    [file, setFile] = useState(null),
    [batch, setBatch] = useState([]),
    [more, setMore] = useState(null),
    [truncated, setTruncated] = useState(false);
  const input = useRef();
  const val = mode === 1 && !source;
  const full =
    text.trim().length > 150 ||
    text.trim().includes("\n") ||
    /[.!?]\s+[A-Z0-9]/.test(text.trim());
  function reset(i) {
    setMode(i);
    setText("");
    setClaim("");
    setUrl("");
    setSource("");
    setError("");
    setBatch([]);
    setFile(null);
    setTruncated(false);
  }
  function sample(s) {
    reset(0);
    setText(s);
    setMore(null);
    setTimeout(() => input.current?.focus(), 10);
  }
  async function submit(e) {
    e.preventDefault();
    setError("");
    try {
      if (mode === 2) {
        if (!file) throw Error("Choose a CSV file first.");
        const data = new FormData();
        data.append("file", file);
        setBusy("Analyzing CSV");
        setBatch(await api("batch", data));
      } else if (val) {
        if (!url.trim()) throw Error("Enter the URL of a public news article.");
        setBusy("Reading article");
        const a = await api("extract", { url });
        setText(a.text);
        setSource(a.url);
        setTruncated(a.truncated);
      } else {
        if (text.trim().length < 10)
          throw Error("Please add at least 10 characters of news text.");
        setBusy(live ? "Checking sources" : "Analyzing");
        onResult(
          await api("analyze", {
            text,
            claim: full ? claim : "",
            url: source,
            live,
          }),
        );
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  }
  function upload(f) {
    setError("");
    setFile(f);
    setBatch([]);
  }
  return (
    <>
      <div className="hero">
        <div>
          <div className="kicker">
            <span /> NEWS ANALYZER
          </div>
          <h1>
            Check a story<span>.</span>
          </h1>
          <p>
            Search {config.archive.total.toLocaleString("en-US")} archived
            fact-checks and analyze writing style.
          </p>
        </div>
        <img src="/art.svg" alt="" />
      </div>
      <form className="card composer" onSubmit={submit}>
        <div className="tabs">
          {tabs.map(([title, Icon], i) => (
            <button
              key={i}
              type="button"
              className={mode === i ? "active" : ""}
              aria-pressed={mode === i}
              disabled={!!busy}
              onClick={() => i !== mode && reset(i)}
            >
              <Icon />
              {title}
            </button>
          ))}
        </div>
        <div className="pad">
          {mode === 2 ? (
            <>
              <label
                className="drop"
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  upload(e.dataTransfer.files[0]);
                }}
              >
                <input
                  type="file"
                  accept=".csv"
                  className="sr-only"
                  onChange={(e) => upload(e.target.files[0])}
                />
                <UploadCloud size={32} />
                <b>{file?.name || "Choose a CSV or drop it here"}</b>
                <small>
                  UTF-8 · 100 rows · 1 MB max · text column required
                </small>
              </label>
              <button
                type="button"
                className="link mt-3"
                onClick={() =>
                  saveCSV(
                    ["text"],
                    samples.map((s) => [s[2]]),
                    "truthlens-sample",
                  )
                }
              >
                <Download />
                Download sample CSV
              </button>
            </>
          ) : val ? (
            <div className="url">
              <label htmlFor="url">Public article URL</label>
              <input
                id="url"
                placeholder="https://example.com/news/article"
                type="url"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
              />
              <p>
                We’ll fetch the page so you can review its text before analysis.
              </p>
            </div>
          ) : (
            <>
              {source && (
                <div className="between mb-3 gap-3">
                  <small className="truncate">{source}</small>
                  <button
                    type="button"
                    className="link shrink-0"
                    onClick={() => reset(1)}
                  >
                    Change URL
                  </button>
                </div>
              )}
              {truncated && <p>Showing the first 30,000 characters.</p>}
              <div className="entry">
                <textarea
                  aria-label="News text"
                  ref={input}
                  maxLength={30000}
                  placeholder="Paste a headline, claim, or full article here…"
                  value={text}
                  onChange={(e) => {
                    setText(e.target.value);
                    if (claim === initial) setClaim("");
                  }}
                />
                <div className="between">
                  <small>
                    {text.trim() ? text.trim().split(/\s+/).length : 0} words
                  </small>
                  <div className="flex gap-3 items-center">
                    {text && (
                      <button
                        className="link"
                        type="button"
                        onClick={() => reset(mode)}
                      >
                        Clear
                      </button>
                    )}
                    <small>{text.length.toLocaleString()} / 30,000</small>
                  </div>
                </div>
              </div>
              {full && (
                <div className="mt-4">
                  <label htmlFor="claim">Which claim should we verify?</label>
                  <input
                    id="claim"
                    maxLength={400}
                    value={claim}
                    onChange={(e) => setClaim(e.target.value)}
                    placeholder="Leave blank to use the first sentence or headline"
                  />
                  <small>
                    Only this claim gets an evidence verdict. The model reads
                    the full article.
                  </small>
                </div>
              )}
            </>
          )}
          {error && (
            <div className="error" role="alert">
              {error}
            </div>
          )}
          <div className="between actions gap-3">
            {mode === 2 ? (
              <small>Local checks only</small>
            ) : val ? (
              <small>Public pages only</small>
            ) : (
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  role="switch"
                  aria-checked={live}
                  className="switch"
                  onClick={() => setLive(!live)}
                >
                  <span />
                  <Globe2 size={16} />
                  Live sources
                </button>
                <button
                  type="button"
                  aria-label="Source settings"
                  className="muted"
                  onClick={guide}
                >
                  <Info size={15} />
                </button>
              </div>
            )}
            <button className="primary" disabled={!!busy}>
              {busy ? (
                <>
                  <Spin />
                  {busy}…
                </>
              ) : (
                <>
                  {mode === 2
                    ? "Analyze CSV"
                    : val
                      ? "Fetch article"
                      : "Analyze now"}
                  <ArrowRight />
                </>
              )}
            </button>
          </div>
          {live && mode !== 2 && !val && (
            <small className="block mt-3">
              The claim goes to Wikipedia
              {config.google ? ", Google Fact Check" : ""}
              {config.web ? ", Tavily" : ""}
              {config.ai ? " and Gemini with retrieved excerpts" : ""}. Avoid
              private details.
            </small>
          )}
        </div>
      </form>
      {batch.length > 0 ? (
        <section>
          <div className="between">
            <h2>{batch.length} reports</h2>
            <button
              className="link"
              onClick={() =>
                saveCSV(
                  ["claim", "verdict", "ML class", "ML confidence (%)"],
                  batch.map((b) => [
                    b.claim,
                    b.verdict,
                    b.ml.label,
                    b.ml.confidence,
                  ]),
                  "truthlens-results",
                )
              }
            >
              <Download />
              Export CSV
            </button>
          </div>
          <div className="card mt-4">
            {batch.map((b) => (
              <button className="row" key={b.id} onClick={() => open(b.id)}>
                <span>{b.claim}</span>
                <Badge value={b.verdict} />
              </button>
            ))}
          </div>
        </section>
      ) : (
        <section>
          <div className="between">
            <h2>Try an example</h2>
            <button
              className="link"
              disabled={!!busy}
              onClick={async () => {
                try {
                  setMore(await api("examples"));
                } catch (e) {
                  setError(e.message);
                }
              }}
            >
              All examples <ArrowRight />
            </button>
          </div>
          <div className="examples">
            {samples.map(([name, Icon, txt], i) => (
              <button
                key={i}
                className={"card example e" + i}
                disabled={!!busy}
                onClick={() => sample(txt)}
              >
                <div className="between">
                  <span>
                    <i>
                      <Icon size={17} />
                    </i>
                    {name}
                  </span>
                  <ArrowUpRight size={17} />
                </div>
                {txt}
              </button>
            ))}
          </div>
        </section>
      )}
      {more && (
        <Modal title="Reference claims" close={() => setMore(null)}>
          <p className="mb-3">Choose a claim to load it in the analyzer.</p>
          {more.map((s) => (
            <button
              key={s.claim}
              className="row"
              onClick={() => sample(s.claim)}
            >
              <span>
                {s.claim}
                <small className="block mt-1">{s.publisher}</small>
              </span>
              <ArrowUpRight size={16} />
            </button>
          ))}
        </Modal>
      )}
    </>
  );
}
