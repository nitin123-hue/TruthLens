import React, { useEffect, useRef } from "react";
import { LoaderCircle, X, Check, HelpCircle, Minus } from "lucide-react";

export async function api(path, body, method) {
  const multipart = body instanceof FormData;
  const r = await fetch("/api/" + path, {
    method: method || (body ? "POST" : "GET"),
    body: multipart ? body : JSON.stringify(body),
    headers: body && !multipart ? { "Content-Type": "application/json" } : {},
  });
  if (!r.ok) {
    const err = await r.json().catch(() => ({}));
    throw Error(
      Array.isArray(err.detail)
        ? err.detail[0].msg
        : err.detail || "Request failed. Check the server and try again.",
    );
  }
  return r.json();
}
export const date = (t) =>
  new Date(t * 1000).toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
export const percent = (n) => (100 * n).toFixed(2) + "%";
export function Spin() {
  return <LoaderCircle className="animate-spin" size={17} />;
}
export const verdicts = [
  "True",
  "False",
  "Partially true",
  "Misleading",
  "Insufficient evidence",
];
export function Badge({ value }) {
  const Icon =
    value === "True"
      ? Check
      : value === "False"
        ? X
        : value === verdicts[4]
          ? HelpCircle
          : Minus;
  return (
    <span className={"badge v" + verdicts.indexOf(value)}>
      <Icon size={14} />
      {value}
    </span>
  );
}
export function Modal({ title, close, children }) {
  const ref = useRef(null);
  useEffect(() => {
    let d = ref.current;
    d.showModal();
    return () => d.close();
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={close}
      onClick={(e) => e.target === ref.current && close()}
    >
      <div className="p-6">
        <div className="between mb-5">
          <h2>{title}</h2>
          <button className="icon" onClick={close} aria-label="Close">
            <X />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
export function saveCSV(headers, rows, name) {
  const cell = (x) => {
    let s = String(x ?? "");
    if (/^[\s]*[=+@-]/.test(s)) s = "'" + s;
    return '"' + s.replaceAll('"', '""') + '"';
  };
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob(
      [
        "\uFEFF" +
          [headers, ...rows].map((row) => row.map(cell).join(",")).join("\r\n"),
      ],
      { type: "text/csv;charset=utf-8" },
    ),
  );
  a.download = name + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
