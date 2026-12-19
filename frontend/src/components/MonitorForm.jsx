import { useEffect, useState } from "react";
import { CloseIcon } from "./icons";

const DEFAULT_FORM = {
  name: "",
  url: "https://",
  method: "GET",
  expected_status: 200,
  interval_minutes: 1,
  timeout_seconds: 10,
  keyword: "",
};

export default function MonitorForm({ open, initial = null, onClose, onSubmit, submitting = false }) {
  const [form, setForm] = useState(DEFAULT_FORM);
  const [error, setError] = useState("");

  useEffect(() => {
    if (open) {
      setError("");
      if (initial) {
        setForm({
          name: initial.name || "",
          url: initial.url || "https://",
          method: initial.method || "GET",
          expected_status: initial.expected_status ?? 200,
          interval_minutes: initial.interval_minutes ?? 1,
          timeout_seconds: initial.timeout_seconds ?? 10,
          keyword: initial.keyword || "",
        });
      } else {
        setForm(DEFAULT_FORM);
      }
    }
  }, [open, initial]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  const update = (key, val) => setForm((prev) => ({ ...prev, [key]: val }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (!form.name.trim()) {
      setError("Please enter a monitor name.");
      return;
    }
    if (!/^https?:\/\/.+/i.test(form.url.trim())) {
      setError("URL must start with http:// or https://");
      return;
    }
    try {
      await onSubmit({
        ...form,
        name: form.name.trim(),
        url: form.url.trim(),
        expected_status: Number(form.expected_status),
        interval_minutes: Number(form.interval_minutes),
        timeout_seconds: Number(form.timeout_seconds),
      });
    } catch (err) {
      setError(err.message || "Could not save monitor.");
    }
  };

  return (
    <div
      className="pp-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="monitor-drawer-title"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="pp-drawer">
        <div className="pp-drawer-header">
          <div>
            <h2 id="monitor-drawer-title" style={{ fontSize: "1.1rem" }}>
              {initial ? "Edit monitor" : "Add monitor"}
            </h2>
            <p className="text-muted-pp mb-0" style={{ fontSize: "0.8rem" }}>
              Configure HTTP check cadence, validation, and timeout.
            </p>
          </div>
          <button
            type="button"
            className="btn-pp btn-pp-ghost btn-icon"
            onClick={onClose}
            aria-label="Close form"
          >
            <CloseIcon size={17} />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="d-flex flex-column flex-grow-1 overflow-hidden">
          <div className="pp-drawer-body">
            {error && (
              <div
                className="mb-3 px-3 py-2 rounded"
                style={{
                  background: "var(--danger-soft)",
                  border: "1px solid var(--danger-border)",
                  color: "var(--danger)",
                  fontSize: "0.85rem",
                }}
                role="alert"
              >
                {error}
              </div>
            )}

            <div className="mb-3">
              <label className="form-label-pp" htmlFor="mon-name">
                Display name
              </label>
              <input
                id="mon-name"
                type="text"
                className="form-control"
                placeholder="e.g. Core REST API"
                value={form.name}
                onChange={(e) => update("name", e.target.value)}
                required
                autoFocus
              />
            </div>

            <div className="mb-3">
              <label className="form-label-pp" htmlFor="mon-url">
                Endpoint URL
              </label>
              <input
                id="mon-url"
                type="url"
                className="form-control font-mono-num"
                placeholder="https://api.example.com/health"
                value={form.url}
                onChange={(e) => update("url", e.target.value)}
                required
              />
            </div>

            <div className="row g-3 mb-3">
              <div className="col-6">
                <label className="form-label-pp" htmlFor="mon-method">
                  HTTP method
                </label>
                <select
                  id="mon-method"
                  className="form-select"
                  value={form.method}
                  onChange={(e) => update("method", e.target.value)}
                >
                  <option value="GET">GET</option>
                  <option value="HEAD">HEAD</option>
                  <option value="POST">POST</option>
                </select>
              </div>
              <div className="col-6">
                <label className="form-label-pp" htmlFor="mon-status">
                  Expected status
                </label>
                <input
                  id="mon-status"
                  type="number"
                  min={100}
                  max={599}
                  className="form-control font-mono-num"
                  value={form.expected_status}
                  onChange={(e) => update("expected_status", e.target.value)}
                  required
                />
              </div>
            </div>

            <div className="row g-3 mb-3">
              <div className="col-6">
                <label className="form-label-pp" htmlFor="mon-interval">
                  Check interval
                </label>
                <select
                  id="mon-interval"
                  className="form-select"
                  value={form.interval_minutes}
                  onChange={(e) => update("interval_minutes", e.target.value)}
                >
                  <option value={1}>Every 1 minute</option>
                  <option value={2}>Every 2 minutes</option>
                  <option value={5}>Every 5 minutes</option>
                  <option value={10}>Every 10 minutes</option>
                  <option value={30}>Every 30 minutes</option>
                </select>
              </div>
              <div className="col-6">
                <label className="form-label-pp" htmlFor="mon-timeout">
                  Timeout (seconds)
                </label>
                <input
                  id="mon-timeout"
                  type="number"
                  min={1}
                  max={60}
                  className="form-control font-mono-num"
                  value={form.timeout_seconds}
                  onChange={(e) => update("timeout_seconds", e.target.value)}
                  required
                />
              </div>
            </div>

            <div className="mb-2">
              <label className="form-label-pp" htmlFor="mon-keyword">
                Response must contain <span className="text-subtle-pp">(optional)</span>
              </label>
              <input
                id="mon-keyword"
                type="text"
                className="form-control font-mono-num"
                placeholder='e.g. "ok" or healthy'
                value={form.keyword}
                onChange={(e) => update("keyword", e.target.value)}
              />
              <div className="text-subtle-pp mt-1" style={{ fontSize: "0.75rem" }}>
                Ignored for HEAD requests. Fails the check if the phrase is missing.
              </div>
            </div>
          </div>

          <div className="pp-drawer-footer">
            <button type="button" className="btn-pp btn-pp-secondary" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn-pp btn-pp-primary" disabled={submitting}>
              {submitting ? "Saving..." : initial ? "Save changes" : "Create monitor"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
