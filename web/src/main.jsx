import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  ScanSearch,
  History,
  ChartNoAxesCombined,
  Boxes,
  CircleHelp,
  ChevronRight,
  Sun,
  Moon,
  Menu,
  LogOut,
  UserRound,
  ArrowRight,
  BookOpen,
  ExternalLink,
} from "lucide-react";
import { api, Modal, Spin } from "./lib";
import { Analyzer } from "./Analyzer";
import { Result, HistoryView, Models, ReviewSearch } from "./Views";
import "./style.css";
const nav = [
  ["Analyzer", ScanSearch],
  ["History", History],
  ["Analytics", ChartNoAxesCombined],
  ["Model performance", Boxes],
  ["Fact-check archive", BookOpen],
];
function Auth({ done, close }) {
  const [register, setRegister] = useState(false),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    try {
      await api("auth", {
        ...Object.fromEntries(new FormData(e.target)),
        register,
      });
      await done();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Modal title={register ? "Create account" : "Sign in"} close={close}>
      <form className="auth" onSubmit={submit}>
        <p>
          Accounts live on this server. Guest reports stay separate and won’t
          transfer when you sign in.
        </p>
        <label>
          Email
          <input
            type="email"
            required
            name="email"
            autoComplete="email"
            maxLength="200"
            placeholder="name@example.com"
          />
        </label>
        <label>
          Password
          <input
            type="password"
            required
            name="password"
            minLength="8"
            maxLength="128"
            placeholder="At least 8 characters"
            autoComplete={register ? "new-password" : "current-password"}
          />
        </label>
        {error && <div className="error">{error}</div>}
        <button className="primary" disabled={busy}>
          {busy ? <Spin /> : register ? "Create account" : "Sign in"}
        </button>
        <button
          type="button"
          className="link"
          onClick={() => {
            setRegister(!register);
            setError("");
          }}
        >
          {register ? "Already registered? Sign in" : "Create a new account"}{" "}
          <ArrowRight />
        </button>
      </form>
    </Modal>
  );
}
function Guide({ config, close }) {
  return (
    <Modal title="How TruthLens works" close={close}>
      <div className="guide">
        <h3>1. Choose one checkable claim</h3>
        <p>
          Paste an English headline or article. If you don’t select a claim, we
          use the first sentence or line, up to 400 characters. The verdict
          covers only that claim.
        </p>
        <h3>2. Review the evidence</h3>
        <p>
          Local mode compares your claim with{" "}
          {config.archive?.total.toLocaleString()} archived reviews and{" "}
          {config.claims} reference examples. Only an exact match with a
          supported rating gets an automatic verdict. Related sources are
          reading suggestions.
        </p>
        <p>
          Live sources adds Wikipedia and any configured providers. Set keys in
          the project’s .env file, then restart the server. For new stories use
          Tavily with Gemini, or Google Fact Check for exact published reviews.
        </p>
        {[
          ["Wikipedia search", true],
          ["Google Fact Check", config.google],
          ["Tavily web search", config.web],
          ["Gemini assessment", config.ai],
          ["Sentence Transformers + FAISS", config.semantic],
        ].map(([name, on]) => (
          <div key={name} className="between py-1">
            <span>{name}</span>
            <small className={on ? "accent" : ""}>
              {on ? "Enabled" : "Optional · off"}
            </small>
          </div>
        ))}
        <h3>3. Interpret the classifier</h3>
        <p>
          The classifier reads the entire text and predicts which WELFake class
          it resembles. Its confidence does not tell you whether a claim is
          true. Short claims often produce unreliable predictions.
        </p>
        <h3>Privacy</h3>
        <p>
          Submitted text and reports are stored in SQLite on this server. You
          can delete individual reports from History. Guest access lasts up to
          seven days in this browser. Live searches send the selected claim to
          enabled services. Fetching a URL contacts its website.
        </p>
        <a className="link" href="/docs" target="_blank" rel="noreferrer">
          Explore the REST API <ExternalLink />
        </a>
      </div>
    </Modal>
  );
}
function App() {
  const [page, setPage] = useState(0),
    [result, setResult] = useState(null),
    [modal, setModal] = useState(""),
    [status, setStatus] = useState(null),
    [dark, setDark] = useState(localStorage.theme === "dark"),
    [menu, setMenu] = useState(false),
    [error, setError] = useState("");
  const [preset, setPreset] = useState("");
  const go = (i) => {
    setPreset("");
    setPage(i);
    setResult(null);
    setMenu(false);
    setError("");
    window.scrollTo(0, 0);
  };
  const init = async () => {
    try {
      setStatus(await api("status"));
      setModal("");
      go(0);
    } catch (e) {
      setError(e.message);
    }
  };
  useEffect(() => {
    init();
  }, []);
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.theme = dark ? "dark" : "light";
  }, [dark]);
  useEffect(() => {
    const hide = (e) => {
      if (e.key === "Escape") setMenu(false);
    };
    window.addEventListener("keydown", hide);
    return () => window.removeEventListener("keydown", hide);
  }, []);
  function show(r) {
    setResult(r);
    window.scrollTo(0, 0);
  }
  async function open(id) {
    try {
      show(await api("history/" + id));
    } catch (e) {
      setError(e.message);
    }
  }
  const guide = () => {
    setMenu(false);
    setModal("guide");
  };
  async function auth() {
    setMenu(false);
    if (!status?.email) {
      setModal("auth");
      return;
    }
    try {
      await api("logout", {});
      setStatus(null);
      await init();
    } catch (e) {
      setError(e.message);
    }
  }
  return (
    <>
      {menu && (
        <button
          className="shade"
          onClick={() => setMenu(false)}
          aria-label="Close navigation"
        />
      )}
      <aside className={menu ? "shown" : ""}>
        <button className="brand" onClick={() => go(0)}>
          <img src="/lens.svg" alt="" />
          TruthLens
        </button>
        <nav>
          {[0, 4, 1, 2, 3].map((i) => {
            const [title, Icon] = nav[i];
            return (
              <React.Fragment key={i}>
                {(i === 0 || i === 2) && (
                  <div className="nav-title">
                    {i ? "Insights" : "Workspace"}
                  </div>
                )}
                <button
                  className={page === i ? "current" : ""}
                  onClick={() => go(i)}
                >
                  <Icon />
                  {title}
                </button>
              </React.Fragment>
            );
          })}
        </nav>
        <div className="grow" />
        <button className="side-help" onClick={guide}>
          <CircleHelp />
          How it works
        </button>
        <div className="profile">
          <span>
            <UserRound size={18} />
          </span>
          <div className="min-w-0">
            <b className="truncate block">{status?.email || "Guest"}</b>
            <small>{status?.email ? "Local account" : "Local workspace"}</small>
          </div>
          {status?.email && (
            <button aria-label="Sign out" className="ml-auto" onClick={auth}>
              <LogOut size={17} />
            </button>
          )}
        </div>
      </aside>
      <main>
        <header>
          <div className="flex gap-3 items-center">
            <button
              aria-label="Open navigation"
              className="hamburger"
              onClick={() => setMenu(true)}
            >
              <Menu />
            </button>
            <span className="crumb">
              Workspace <ChevronRight size={15} />
            </span>
            <b>{result ? "Analysis report" : nav[page][0]}</b>
          </div>
          <div className="head-actions">
            <span className="ready">
              <i />
              {status ? "Model ready" : "Connecting"}
            </span>
            <button
              className="icon"
              aria-label={dark ? "Light mode" : "Dark mode"}
              onClick={() => setDark(!dark)}
            >
              {dark ? <Sun size={19} /> : <Moon size={19} />}
            </button>
            {!status?.email && (
              <button onClick={auth} className="secondary">
                Sign in <ArrowRight />
              </button>
            )}
          </div>
        </header>
        <div className="content">
          {error && (
            <div className="error mb-5">
              {error}{" "}
              <button className="link" onClick={init}>
                Retry
              </button>
            </div>
          )}
          {status ? (
            <>
              <div hidden={!!result}>
                {page === 0 ? (
                  <Analyzer
                    key={status.email || "guest"}
                    initial={preset}
                    onResult={show}
                    config={status.settings}
                    open={open}
                    guide={guide}
                  />
                ) : page === 4 ? (
                  <ReviewSearch
                    config={status.settings}
                    start={(c) => {
                      go(0);
                      setPreset(c);
                    }}
                  />
                ) : page === 3 ? (
                  <Models />
                ) : (
                  <HistoryView
                    key={page}
                    analytics={page === 2}
                    open={open}
                    start={() => go(0)}
                  />
                )}
              </div>
              {result && (
                <Result r={result} back={() => go(page)} guide={guide} />
              )}
            </>
          ) : (
            !error && <Spin />
          )}
        </div>
      </main>
      {modal === "auth" && <Auth done={init} close={() => setModal("")} />}
      {modal === "guide" && (
        <Guide config={status?.settings || {}} close={() => setModal("")} />
      )}
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
