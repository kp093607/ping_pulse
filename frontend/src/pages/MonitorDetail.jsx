import { useCallback, useState } from "react";
import { api } from "../api/client";
import EmptyState from "../components/EmptyState";
import IncidentItem from "../components/IncidentItem";
import LatencyChart from "../components/LatencyChart";
import MonitorForm from "../components/MonitorForm";
import RiskBadge from "../components/RiskBadge";
import SegmentedTabs from "../components/SegmentedTabs";
import { SkeletonLine, StatCardSkeleton } from "../components/Skeleton";
import StatusDot from "../components/StatusDot";
import { useToast } from "../components/Toasts";
import UptimeStrip from "../components/UptimeStrip";
import {
  AlertTriangleIcon,
  ArrowLeftIcon,
  CopyIcon,
  EditIcon,
  LockIcon,
  PauseIcon,
  PlayIcon,
  RefreshIcon,
  TrashIcon,
} from "../components/icons";
import { useFetch } from "../hooks/useFetch";
import { usePolling } from "../hooks/usePolling";
import { formatDateTime, formatMs, formatRelativeTime, formatUptime } from "../utils/format";

const RANGE_OPTIONS = [
  { value: "1h", label: "1h" },
  { value: "24h", label: "24h" },
  { value: "7d", label: "7d" },
  { value: "30d", label: "30d" },
];

export default function MonitorDetail({ monitorId, navigate }) {
  const { pushToast } = useToast();
  const [range, setRange] = useState("24h");
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [checkingNow, setCheckingNow] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const monitor = useFetch(`/monitors/${monitorId}/`);
  const stats = useFetch(`/monitors/${monitorId}/stats/?days=30`);
  const logs = useFetch(`/monitors/${monitorId}/logs/?range=${range}`);
  const recent = useFetch(`/monitors/${monitorId}/recent-checks/?limit=90`);
  const incidents = useFetch(`/incidents/?monitor=${monitorId}`);

  const refreshAll = useCallback(
    ({ silent = true } = {}) => {
      monitor.refetch({ silent });
      stats.refetch({ silent });
      logs.refetch({ silent });
      recent.refetch({ silent });
      incidents.refetch({ silent });
    },
    [monitor.refetch, stats.refetch, logs.refetch, recent.refetch, incidents.refetch]
  );

  usePolling(() => refreshAll({ silent: true }), 15000, true);

  const mon = monitor.data;
  const recentChecks = recent.data?.results || [];
  const stripItems = [...recentChecks].reverse();
  const incidentList = incidents.data?.results || [];

  const handleCheckNow = async () => {
    setCheckingNow(true);
    try {
      const res = await api.post(`/monitors/${monitorId}/check-now/`);
      const c = res.check;
      pushToast(
        c.is_up
          ? `Check succeeded: HTTP ${c.status_code} in ${formatMs(c.response_time_ms)}`
          : `Check failed: ${c.error || `HTTP ${c.status_code}`}`,
        c.is_up ? "success" : "danger"
      );
      refreshAll({ silent: true });
    } catch (err) {
      pushToast(err.message || "Check failed", "danger");
    } finally {
      setCheckingNow(false);
    }
  };

  const handleTogglePause = async () => {
    if (!mon) return;
    try {
      const endpoint = mon.is_active ? "pause" : "resume";
      await api.post(`/monitors/${monitorId}/${endpoint}/`);
      pushToast(mon.is_active ? "Monitor paused" : "Monitor resumed", "info");
      refreshAll({ silent: true });
    } catch (err) {
      pushToast(err.message, "danger");
    }
  };

  const handleUpdate = async (payload) => {
    setSaving(true);
    try {
      await api.put(`/monitors/${monitorId}/`, payload);
      setEditing(false);
      pushToast("Monitor updated", "success");
      refreshAll({ silent: true });
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    try {
      await api.del(`/monitors/${monitorId}/`);
      pushToast("Monitor deleted", "info");
      navigate("/dashboard");
    } catch (err) {
      pushToast(err.message, "danger");
    }
  };

  const copyBadge = () => {
    const md = `![${mon?.name || "uptime"}](${window.location.origin}/api/badge/${monitorId}.svg)`;
    navigator.clipboard?.writeText(md).then(
      () => pushToast("Markdown badge snippet copied", "success"),
      () => pushToast("Copy failed — select the snippet manually", "warning")
    );
  };

  if (monitor.loading) {
    return (
      <div className="container-pp page-enter">
        <SkeletonLine width={120} height={16} className="mb-3" />
        <SkeletonLine width={280} height={32} className="mb-4" />
        <div className="row g-3 mb-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <div className="col-6 col-lg-3" key={i}>
              <StatCardSkeleton />
            </div>
          ))}
        </div>
        <div className="pp-card p-4">
          <SkeletonLine width="100%" height={220} />
        </div>
      </div>
    );
  }

  if (monitor.error || !mon) {
    return (
      <div className="container-pp page-enter">
        <div className="pp-card">
          <EmptyState
            title="Monitor not found"
            description={monitor.error || "This monitor may have been removed."}
            actionLabel="Back to dashboard"
            onAction={() => navigate("/dashboard")}
          />
        </div>
      </div>
    );
  }

  const sslWarn =
    mon.ssl_days_remaining !== null &&
    mon.ssl_days_remaining !== undefined &&
    mon.ssl_days_remaining < 14;

  const badgeUrl = `/api/badge/${mon.id}.svg`;
  const anomalyCount = stats.data?.anomaly_count || 0;

  return (
    <div className="container-pp page-enter">
      {/* Breadcrumb */}
      <button
        type="button"
        className="btn-pp btn-pp-ghost btn-pp-sm mb-3 px-0"
        onClick={() => navigate("/dashboard")}
      >
        <ArrowLeftIcon size={14} />
        <span>Back to dashboard</span>
      </button>

      {/* Header */}
      <div className="d-flex flex-column flex-lg-row align-items-lg-start justify-content-between gap-3 mb-4">
        <div className="min-w-0">
          <div className="d-flex align-items-center gap-3 flex-wrap">
            <StatusDot status={mon.current_status} />
            <h1 className="page-title">{mon.name}</h1>
            <RiskBadge level={mon.risk_level} />
            {mon.in_maintenance && <span className="pp-badge pp-badge-accent">Maintenance</span>}
          </div>
          <div className="d-flex flex-wrap align-items-center gap-3 mt-2 font-mono-num text-muted-pp" style={{ fontSize: "0.82rem" }}>
            <span className="text-break">{mon.url}</span>
            <span className="pp-badge">{mon.method}</span>
            <span>Every {mon.interval_minutes}m</span>
            <span>Expect {mon.expected_status}</span>
            {mon.last_checked && <span>Checked {formatRelativeTime(mon.last_checked)}</span>}
          </div>
        </div>

        <div className="d-flex flex-wrap align-items-center gap-2 flex-shrink-0">
          <button
            type="button"
            className="btn-pp btn-pp-primary btn-pp-sm"
            onClick={handleCheckNow}
            disabled={checkingNow}
          >
            <RefreshIcon size={14} className={checkingNow ? "spin" : ""} />
            <span>{checkingNow ? "Checking..." : "Check now"}</span>
          </button>
          <button type="button" className="btn-pp btn-pp-secondary btn-pp-sm" onClick={handleTogglePause}>
            {mon.is_active ? <PauseIcon size={14} /> : <PlayIcon size={14} />}
            <span>{mon.is_active ? "Pause" : "Resume"}</span>
          </button>
          <button type="button" className="btn-pp btn-pp-secondary btn-pp-sm" onClick={() => setEditing(true)}>
            <EditIcon size={14} />
            <span>Edit</span>
          </button>
          <button
            type="button"
            className="btn-pp btn-pp-danger btn-pp-sm"
            onClick={() => setConfirmDelete(true)}
            aria-label="Delete monitor"
          >
            <TrashIcon size={14} />
          </button>
        </div>
      </div>

      {/* Insight banners: Anomaly + SSL expiry */}
      {(anomalyCount > 0 || sslWarn) && (
        <div className="row g-3 mb-4">
          {anomalyCount > 0 && (
            <div className="col-12 col-md-6">
              <div className="info-banner mb-0">
                <AlertTriangleIcon size={16} style={{ color: "var(--warning)", flexShrink: 0 }} />
                <div>
                  <strong>Unusual slowness detected.</strong> {anomalyCount} anomalous check
                  {anomalyCount > 1 ? "s" : ""} (z-score &gt; 3 vs. 7-day baseline) recorded.
                </div>
              </div>
            </div>
          )}
          {sslWarn && (
            <div className="col-12 col-md-6">
              <div className="info-banner mb-0">
                <LockIcon size={16} style={{ color: "var(--warning)", flexShrink: 0 }} />
                <div>
                  <strong>SSL certificate expiring soon.</strong> Renew within{" "}
                  <span className="font-mono-num">{mon.ssl_days_remaining}</span> day
                  {mon.ssl_days_remaining === 1 ? "" : "s"} ({formatDateTime(mon.ssl_expires_at)}).
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Stats row */}
      <div className="row g-3 mb-4">
        <div className="col-6 col-md-4 col-xl-2">
          <div className="stat-card h-100">
            <div className="stat-label">30d Uptime</div>
            <div className="stat-value" style={{ fontSize: "1.45rem", color: "var(--success)" }}>
              {formatUptime(stats.data?.uptime_percent)}
            </div>
          </div>
        </div>
        <div className="col-6 col-md-4 col-xl-2">
          <div className="stat-card h-100">
            <div className="stat-label">Avg latency</div>
            <div className="stat-value" style={{ fontSize: "1.45rem" }}>
              {formatMs(stats.data?.avg_ms)}
            </div>
          </div>
        </div>
        <div className="col-6 col-md-4 col-xl-2">
          <div className="stat-card h-100">
            <div className="stat-label">Min</div>
            <div className="stat-value" style={{ fontSize: "1.45rem" }}>
              {formatMs(stats.data?.min_ms)}
            </div>
          </div>
        </div>
        <div className="col-6 col-md-4 col-xl-2">
          <div className="stat-card h-100">
            <div className="stat-label">Max</div>
            <div className="stat-value" style={{ fontSize: "1.45rem" }}>
              {formatMs(stats.data?.max_ms)}
            </div>
          </div>
        </div>
        <div className="col-6 col-md-4 col-xl-2">
          <div className="stat-card h-100">
            <div className="stat-label">p95 latency</div>
            <div className="stat-value" style={{ fontSize: "1.45rem", color: "var(--accent)" }}>
              {formatMs(stats.data?.p95_ms)}
            </div>
          </div>
        </div>
        <div className="col-6 col-md-4 col-xl-2">
          <div className="stat-card h-100">
            <div className="stat-label">SSL expiry</div>
            <div
              className="stat-value"
              style={{ fontSize: "1.45rem", color: sslWarn ? "var(--warning)" : "var(--text)" }}
            >
              {mon.ssl_days_remaining != null ? `${mon.ssl_days_remaining}d` : "N/A"}
            </div>
          </div>
        </div>
      </div>

      {/* Latency area chart */}
      <div className="pp-card p-4 mb-4">
        <div className="d-flex flex-column flex-sm-row align-items-sm-center justify-content-between gap-3 mb-3">
          <div>
            <h2 style={{ fontSize: "1rem" }}>Response time</h2>
            <p className="text-subtle-pp mb-0" style={{ fontSize: "0.78rem" }}>
              Amber markers indicate statistical latency anomalies (z-score &gt; 3).
            </p>
          </div>
          <SegmentedTabs
            options={RANGE_OPTIONS}
            value={range}
            onChange={setRange}
            ariaLabel="Chart time range"
          />
        </div>
        {logs.error ? (
          <div className="text-center py-5 text-muted-pp">{logs.error}</div>
        ) : (
          <LatencyChart points={logs.data?.points || []} rangeKey={range} height={250} />
        )}
      </div>

      {/* 90-check Uptime Strip */}
      <div className="pp-card p-4 mb-4">
        <div className="d-flex align-items-center justify-content-between mb-3">
          <h2 style={{ fontSize: "1rem" }}>Last 90 checks</h2>
          <span className="font-mono-num text-muted-pp" style={{ fontSize: "0.78rem" }}>
            {recentChecks.length} recorded
          </span>
        </div>
        <UptimeStrip items={stripItems} mode="checks" totalSlots={90} />
        <div className="d-flex justify-content-between mt-2 text-subtle-pp" style={{ fontSize: "0.74rem" }}>
          <span>Oldest</span>
          <div className="d-flex gap-3">
            <span><span style={{ color: "var(--success)" }}>●</span> Up</span>
            <span><span style={{ color: "var(--warning)" }}>●</span> Anomaly</span>
            <span><span style={{ color: "var(--danger)" }}>●</span> Down</span>
          </div>
          <span>Latest</span>
        </div>
      </div>

      <div className="row g-4">
        {/* Recent checks table */}
        <div className="col-12 col-xl-7">
          <div className="pp-card overflow-hidden h-100">
            <div className="px-4 py-3" style={{ borderBottom: "1px solid var(--border)" }}>
              <h2 style={{ fontSize: "1rem" }}>Recent checks</h2>
            </div>
            {recentChecks.length === 0 ? (
              <EmptyState title="No checks yet" description="Run a manual check or wait for the scheduler." />
            ) : (
              <div className="table-responsive">
                <table className="pp-table">
                  <thead>
                    <tr>
                      <th>Time</th>
                      <th>Status</th>
                      <th>Code</th>
                      <th>Latency</th>
                      <th>Details</th>
                    </tr>
                  </thead>
                  <tbody>
                    {recentChecks.slice(0, 15).map((chk, i) => (
                      <tr key={i}>
                        <td className="font-mono-num text-muted-pp" style={{ fontSize: "0.78rem", whiteSpace: "nowrap" }}>
                          {formatDateTime(chk.checked_at)}
                        </td>
                        <td>
                          {chk.in_maintenance ? (
                            <span className="pp-badge pp-badge-accent">Maint</span>
                          ) : chk.is_up ? (
                            <span className="pp-badge pp-badge-success">
                              {chk.is_anomaly ? "Slow" : "Up"}
                            </span>
                          ) : (
                            <span className="pp-badge pp-badge-danger">Down</span>
                          )}
                        </td>
                        <td className="font-mono-num">{chk.status_code ?? "—"}</td>
                        <td className="font-mono-num">{formatMs(chk.response_time_ms)}</td>
                        <td className="text-muted-pp" style={{ maxWidth: 200 }}>
                          <div className="text-truncate" title={chk.error || "OK"}>
                            {chk.error || (chk.is_anomaly ? "Latency spike (z > 3)" : "OK")}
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

        {/* Incident history + Badge embed */}
        <div className="col-12 col-xl-5 d-flex flex-column gap-4">
          <div className="pp-card overflow-hidden">
            <div className="px-4 py-3" style={{ borderBottom: "1px solid var(--border)" }}>
              <h2 style={{ fontSize: "1rem" }}>Incident history</h2>
            </div>
            {incidentList.length === 0 ? (
              <div className="p-4 text-center text-muted-pp" style={{ fontSize: "0.875rem" }}>
                No incidents recorded for this monitor.
              </div>
            ) : (
              incidentList.slice(0, 8).map((inc) => <IncidentItem key={inc.id} incident={inc} />)
            )}
          </div>

          <div className="pp-card p-4">
            <div className="d-flex align-items-center justify-content-between mb-3">
              <h2 style={{ fontSize: "1rem" }}>Embeddable status badge</h2>
              <button type="button" className="btn-pp btn-pp-secondary btn-pp-sm" onClick={copyBadge}>
                <CopyIcon size={13} />
                <span>Copy MD</span>
              </button>
            </div>
            <div className="mb-3">
              <img src={badgeUrl} alt={`${mon.name} uptime badge`} height="20" />
            </div>
            <div className="code-snippet">
              {`![${mon.name}](${window.location.origin}${badgeUrl})`}
            </div>
          </div>
        </div>
      </div>

      {/* Edit drawer */}
      <MonitorForm
        open={editing}
        initial={mon}
        onClose={() => setEditing(false)}
        onSubmit={handleUpdate}
        submitting={saving}
      />

      {/* Delete confirm modal */}
      {confirmDelete && (
        <div
          className="pp-backdrop pp-backdrop-center"
          role="dialog"
          aria-modal="true"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) setConfirmDelete(false);
          }}
        >
          <div className="pp-modal">
            <div className="pp-modal-header">
              <h3 style={{ fontSize: "1.05rem" }}>Delete monitor</h3>
            </div>
            <div className="pp-modal-body">
              <p className="text-muted-pp mb-0">
                Are you sure you want to delete <strong style={{ color: "var(--text)" }}>{mon.name}</strong>?
                Its incident history and maintenance windows will be removed.
              </p>
            </div>
            <div className="pp-modal-footer">
              <button
                type="button"
                className="btn-pp btn-pp-secondary"
                onClick={() => setConfirmDelete(false)}
              >
                Cancel
              </button>
              <button type="button" className="btn-pp btn-pp-danger" onClick={handleDelete}>
                Delete monitor
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
