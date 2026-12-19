import { useState } from "react";
import { api } from "../api/client";
import EmptyState from "../components/EmptyState";
import { BellIcon, CalendarIcon, PlusIcon, SendIcon, TrashIcon } from "../components/icons";
import { SkeletonLine } from "../components/Skeleton";
import { useToast } from "../components/Toasts";
import { useFetch } from "../hooks/useFetch";
import { formatDateTime } from "../utils/format";

export default function AlertChannels() {
  const { pushToast } = useToast();
  const channels = useFetch("/alert-channels/");
  const logs = useFetch("/alert-logs/");
  const maint = useFetch("/maintenance/");
  const monitors = useFetch("/monitors/?page_size=100");

  const [type, setType] = useState("email");
  const [target, setTarget] = useState("");
  const [adding, setAdding] = useState(false);
  const [testingId, setTestingId] = useState(null);

  // Maintenance window form
  const [mwMonitor, setMwMonitor] = useState("");
  const [mwStart, setMwStart] = useState("");
  const [mwEnd, setMwEnd] = useState("");
  const [mwNote, setMwNote] = useState("");
  const [mwSaving, setMwSaving] = useState(false);

  const channelList = channels.data?.results || [];
  const logList = logs.data?.results || [];
  const mwList = maint.data?.results || [];
  const monList = monitors.data?.results || [];

  const handleAddChannel = async (e) => {
    e.preventDefault();
    if (!target.trim()) return;
    setAdding(true);
    try {
      await api.post("/alert-channels/", { type, target: target.trim(), enabled: true });
      setTarget("");
      pushToast("Alert channel added", "success");
      channels.refetch({ silent: true });
    } catch (err) {
      pushToast(err.message, "danger");
    } finally {
      setAdding(false);
    }
  };

  const handleToggle = async (ch) => {
    try {
      await api.put(`/alert-channels/${ch.id}/`, { enabled: !ch.enabled });
      pushToast(ch.enabled ? "Channel disabled" : "Channel enabled", "info");
      channels.refetch({ silent: true });
    } catch (err) {
      pushToast(err.message, "danger");
    }
  };

  const handleTest = async (ch) => {
    setTestingId(ch.id);
    try {
      const res = await api.post(`/alert-channels/${ch.id}/test/`);
      pushToast(res.success ? `Test alert sent (${res.detail})` : `Test failed: ${res.detail}`, res.success ? "success" : "danger");
      logs.refetch({ silent: true });
    } catch (err) {
      pushToast(err.message || "Test alert failed", "danger");
    } finally {
      setTestingId(null);
    }
  };

  const handleDelete = async (ch) => {
    try {
      await api.del(`/alert-channels/${ch.id}/`);
      pushToast("Channel removed", "info");
      channels.refetch({ silent: true });
    } catch (err) {
      pushToast(err.message, "danger");
    }
  };

  const handleAddMaintenance = async (e) => {
    e.preventDefault();
    if (!mwMonitor || !mwStart || !mwEnd) {
      pushToast("Select a monitor, start time, and end time.", "warning");
      return;
    }
    setMwSaving(true);
    try {
      await api.post("/maintenance/", {
        monitor: Number(mwMonitor),
        starts_at: new Date(mwStart).toISOString(),
        ends_at: new Date(mwEnd).toISOString(),
        note: mwNote.trim(),
      });
      setMwNote("");
      setMwStart("");
      setMwEnd("");
      pushToast("Maintenance window scheduled", "success");
      maint.refetch({ silent: true });
    } catch (err) {
      pushToast(err.message, "danger");
    } finally {
      setMwSaving(false);
    }
  };

  const handleDeleteMaint = async (id) => {
    try {
      await api.del(`/maintenance/${id}/`);
      pushToast("Maintenance window removed", "info");
      maint.refetch({ silent: true });
    } catch (err) {
      pushToast(err.message, "danger");
    }
  };

  const placeholderForType =
    type === "email"
      ? "oncall@company.com"
      : type === "discord"
        ? "https://discord.com/api/webhooks/..."
        : "123456:ABC-botToken|987654321";

  return (
    <div className="container-pp page-enter">
      <div className="mb-4">
        <h1 className="page-title">Alerts &amp; maintenance</h1>
        <p className="page-subtitle mb-0">
          Configure incident notifications, test delivery, and schedule quiet maintenance windows.
        </p>
      </div>

      <div className="row g-4">
        {/* Alert channels */}
        <div className="col-12 col-lg-7 d-flex flex-column gap-4">
          <div className="pp-card p-4">
            <h2 style={{ fontSize: "1rem" }} className="mb-3">
              Add alert channel
            </h2>
            <form onSubmit={handleAddChannel} className="row g-2 align-items-end">
              <div className="col-12 col-sm-3">
                <label className="form-label-pp" htmlFor="ch-type">
                  Channel
                </label>
                <select
                  id="ch-type"
                  className="form-select"
                  value={type}
                  onChange={(e) => setType(e.target.value)}
                >
                  <option value="email">Email</option>
                  <option value="telegram">Telegram</option>
                  <option value="discord">Discord</option>
                </select>
              </div>
              <div className="col-12 col-sm-6">
                <label className="form-label-pp" htmlFor="ch-target">
                  {type === "email"
                    ? "Email address"
                    : type === "discord"
                      ? "Webhook URL"
                      : "Bot token | Chat ID"}
                </label>
                <input
                  id="ch-target"
                  type="text"
                  className="form-control font-mono-num"
                  placeholder={placeholderForType}
                  value={target}
                  onChange={(e) => setTarget(e.target.value)}
                  required
                />
              </div>
              <div className="col-12 col-sm-3">
                <button type="submit" className="btn-pp btn-pp-primary w-100" style={{ height: 40 }} disabled={adding}>
                  <PlusIcon size={15} />
                  <span>{adding ? "Adding..." : "Add"}</span>
                </button>
              </div>
            </form>
            <div className="text-subtle-pp mt-2" style={{ fontSize: "0.75rem" }}>
              In development, Email uses Django&apos;s console backend and prints messages to the server terminal.
            </div>
          </div>

          <div className="pp-card overflow-hidden">
            <div className="px-4 py-3" style={{ borderBottom: "1px solid var(--border)" }}>
              <h2 style={{ fontSize: "1rem" }}>Configured channels</h2>
            </div>
            {channels.loading ? (
              <div className="p-4 d-flex flex-column gap-3">
                <SkeletonLine height={44} />
                <SkeletonLine height={44} />
              </div>
            ) : channelList.length === 0 ? (
              <EmptyState
                icon={BellIcon}
                title="No alert channels"
                description="Add an email, Telegram bot, or Discord webhook to get notified when incidents open."
              />
            ) : (
              <div>
                {channelList.map((ch) => (
                  <div
                    key={ch.id}
                    className="d-flex flex-column flex-sm-row align-items-sm-center justify-content-between gap-3 px-4 py-3"
                    style={{ borderBottom: "1px solid var(--border)" }}
                  >
                    <div className="min-w-0">
                      <div className="d-flex align-items-center gap-2">
                        <span className="pp-badge pp-badge-accent text-capitalize">{ch.type}</span>
                        <span className={`pp-badge ${ch.enabled ? "pp-badge-success" : ""}`}>
                          {ch.enabled ? "Enabled" : "Disabled"}
                        </span>
                      </div>
                      <div className="font-mono-num text-muted-pp text-truncate mt-1" style={{ fontSize: "0.8rem", maxWidth: 360 }}>
                        {ch.target}
                      </div>
                    </div>
                    <div className="d-flex align-items-center gap-2 flex-shrink-0">
                      <div className="form-check form-switch mb-0 me-1">
                        <input
                          className="form-check-input"
                          type="checkbox"
                          role="switch"
                          checked={ch.enabled}
                          onChange={() => handleToggle(ch)}
                          aria-label={`Toggle ${ch.type} channel`}
                        />
                      </div>
                      <button
                        type="button"
                        className="btn-pp btn-pp-secondary btn-pp-sm"
                        onClick={() => handleTest(ch)}
                        disabled={testingId === ch.id}
                      >
                        <SendIcon size={13} />
                        <span>{testingId === ch.id ? "Sending..." : "Test"}</span>
                      </button>
                      <button
                        type="button"
                        className="btn-pp btn-pp-danger btn-pp-sm"
                        onClick={() => handleDelete(ch)}
                        aria-label={`Delete ${ch.type} channel`}
                      >
                        <TrashIcon size={13} />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Maintenance windows */}
        <div className="col-12 col-lg-5 d-flex flex-column gap-4">
          <div className="pp-card p-4">
            <h2 style={{ fontSize: "1rem" }} className="mb-3">
              Schedule maintenance window
            </h2>
            <form onSubmit={handleAddMaintenance} className="d-flex flex-column gap-3">
              <div>
                <label className="form-label-pp" htmlFor="mw-mon">
                  Monitor
                </label>
                <select
                  id="mw-mon"
                  className="form-select"
                  value={mwMonitor}
                  onChange={(e) => setMwMonitor(e.target.value)}
                  required
                >
                  <option value="">Select monitor...</option>
                  {monList.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="row g-2">
                <div className="col-6">
                  <label className="form-label-pp" htmlFor="mw-start">
                    Starts
                  </label>
                  <input
                    id="mw-start"
                    type="datetime-local"
                    className="form-control font-mono-num"
                    value={mwStart}
                    onChange={(e) => setMwStart(e.target.value)}
                    required
                  />
                </div>
                <div className="col-6">
                  <label className="form-label-pp" htmlFor="mw-end">
                    Ends
                  </label>
                  <input
                    id="mw-end"
                    type="datetime-local"
                    className="form-control font-mono-num"
                    value={mwEnd}
                    onChange={(e) => setMwEnd(e.target.value)}
                    required
                  />
                </div>
              </div>
              <div>
                <label className="form-label-pp" htmlFor="mw-note">
                  Note <span className="text-subtle-pp">(optional)</span>
                </label>
                <input
                  id="mw-note"
                  type="text"
                  className="form-control"
                  placeholder="Database upgrade, deploy..."
                  value={mwNote}
                  onChange={(e) => setMwNote(e.target.value)}
                />
              </div>
              <button type="submit" className="btn-pp btn-pp-secondary" disabled={mwSaving}>
                <CalendarIcon size={14} />
                <span>{mwSaving ? "Scheduling..." : "Schedule window"}</span>
              </button>
            </form>
          </div>

          <div className="pp-card overflow-hidden">
            <div className="px-4 py-3" style={{ borderBottom: "1px solid var(--border)" }}>
              <h2 style={{ fontSize: "1rem" }}>Scheduled windows</h2>
            </div>
            {mwList.length === 0 ? (
              <div className="p-4 text-center text-muted-pp" style={{ fontSize: "0.85rem" }}>
                No maintenance windows scheduled.
              </div>
            ) : (
              mwList.map((mw) => (
                <div
                  key={mw.id}
                  className="d-flex align-items-start justify-content-between gap-2 px-4 py-3"
                  style={{ borderBottom: "1px solid var(--border)" }}
                >
                  <div className="min-w-0">
                    <div className="fw-medium" style={{ fontSize: "0.88rem" }}>
                      {mw.monitor_name}
                    </div>
                    <div className="font-mono-num text-muted-pp" style={{ fontSize: "0.74rem" }}>
                      {formatDateTime(mw.starts_at)} → {formatDateTime(mw.ends_at)}
                    </div>
                    {mw.note && (
                      <div className="text-subtle-pp mt-1" style={{ fontSize: "0.78rem" }}>
                        {mw.note}
                      </div>
                    )}
                  </div>
                  <button
                    type="button"
                    className="btn-pp btn-pp-ghost btn-icon"
                    onClick={() => handleDeleteMaint(mw.id)}
                    aria-label="Delete maintenance window"
                  >
                    <TrashIcon size={14} />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Alert delivery log */}
      <div className="pp-card overflow-hidden mt-4">
        <div className="px-4 py-3" style={{ borderBottom: "1px solid var(--border)" }}>
          <h2 style={{ fontSize: "1rem" }}>Recent alert logs</h2>
        </div>
        {logs.error ? (
          <div className="p-4 text-muted-pp" style={{ fontSize: "0.85rem" }}>
            {logs.error}
          </div>
        ) : logList.length === 0 ? (
          <div className="p-4 text-center text-muted-pp" style={{ fontSize: "0.85rem" }}>
            No alert deliveries logged yet.
          </div>
        ) : (
          <div className="table-responsive">
            <table className="pp-table">
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Channel</th>
                  <th>Kind</th>
                  <th>Status</th>
                  <th>Message</th>
                </tr>
              </thead>
              <tbody>
                {logList.map((entry, idx) => (
                  <tr key={idx}>
                    <td className="font-mono-num text-muted-pp" style={{ fontSize: "0.78rem", whiteSpace: "nowrap" }}>
                      {formatDateTime(entry.sent_at)}
                    </td>
                    <td className="text-capitalize">{entry.channel}</td>
                    <td>
                      <span
                        className={`pp-badge ${
                          entry.kind === "down"
                            ? "pp-badge-danger"
                            : entry.kind === "recovered"
                              ? "pp-badge-success"
                              : entry.kind === "anomaly" || entry.kind === "ssl"
                                ? "pp-badge-warning"
                                : "pp-badge-accent"
                        }`}
                      >
                        {entry.kind}
                      </span>
                    </td>
                    <td>
                      <span className={`pp-badge ${entry.success ? "pp-badge-success" : "pp-badge-danger"}`}>
                        {entry.success ? "Sent" : "Failed"}
                      </span>
                    </td>
                    <td className="text-muted-pp" style={{ maxWidth: 420 }}>
                      <div className="text-truncate" title={entry.message}>
                        {entry.message}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
