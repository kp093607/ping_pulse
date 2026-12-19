import { useCallback, useEffect, useState } from "react";
import DonutChart from "../components/DonutChart";
import EmptyState from "../components/EmptyState";
import {
  ActivityIcon,
  AlertTriangleIcon,
  CheckCircleIcon,
  ClockIcon,
  PlusIcon,
  RefreshIcon,
  SearchIcon,
} from "../components/icons";
import MonitorRow from "../components/MonitorRow";
import { MonitorRowSkeleton, StatCardSkeleton } from "../components/Skeleton";
import StatCard from "../components/StatCard";
import { useFetch } from "../hooks/useFetch";
import { usePolling } from "../hooks/usePolling";

export default function Dashboard({ navigate, onAddMonitor, refreshSignal }) {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const query = new URLSearchParams();
  if (search.trim()) query.set("search", search.trim());
  if (statusFilter) query.set("status", statusFilter);
  const monitorsPath = `/monitors/${query.toString() ? `?${query.toString()}` : ""}`;

  const summary = useFetch("/dashboard/summary/");
  const monitors = useFetch(monitorsPath);

  const refreshAll = useCallback(
    ({ silent = true } = {}) => {
      summary.refetch({ silent });
      monitors.refetch({ silent });
    },
    [summary.refetch, monitors.refetch]
  );

  // Silent 15s polling without flicker
  usePolling(() => refreshAll({ silent: true }), 15000, true);

  // Trigger refresh when a monitor is created from the navbar drawer
  useEffect(() => {
    if (refreshSignal > 0) {
      refreshAll({ silent: true });
    }
  }, [refreshSignal, refreshAll]);

  const sumData = summary.data;
  const monitorList = monitors.data?.results || [];
  const openIncidents = sumData?.open_incident_list || [];

  return (
    <div className="container-pp page-enter">
      {/* Header */}
      <div className="d-flex flex-column flex-sm-row align-items-sm-end justify-content-between gap-3 mb-4">
        <div>
          <h1 className="page-title">Overview</h1>
          <p className="page-subtitle mb-0">
            Live availability, response latency, and incident telemetry.
          </p>
        </div>
        <div className="d-flex align-items-center gap-2">
          <button
            type="button"
            className="btn-pp btn-pp-secondary btn-pp-sm"
            onClick={() => refreshAll({ silent: true })}
            disabled={summary.refreshing || monitors.refreshing}
          >
            <RefreshIcon
              size={14}
              className={summary.refreshing || monitors.refreshing ? "spin" : ""}
            />
            <span>Refresh</span>
          </button>
          <button
            type="button"
            className="btn-pp btn-pp-primary btn-pp-sm"
            onClick={onAddMonitor}
          >
            <PlusIcon size={14} />
            <span>Add monitor</span>
          </button>
        </div>
      </div>

      {/* MongoDB offline diagnostic notice */}
      {sumData && sumData.mongo_available === false && (
        <div className="info-banner" role="alert">
          <AlertTriangleIcon size={16} style={{ color: "var(--warning)", flexShrink: 0 }} />
          <div>
            <strong>MongoDB is not connected.</strong> Uptime history, sparklines, and latency
            charts require a running MongoDB instance (<span className="font-mono-num">mongod</span>).
          </div>
        </div>
      )}

      {/* Active incident banner */}
      {openIncidents.length > 0 && (
        <div className="incident-banner stagger-item" role="alert">
          <div className="d-flex align-items-center gap-3 min-w-0">
            <span className="incident-banner-dot" />
            <div className="min-w-0">
              <div className="fw-semibold" style={{ color: "var(--danger)", fontSize: "0.92rem" }}>
                {sumData.open_incidents} open incident{sumData.open_incidents > 1 ? "s" : ""} detected
              </div>
              <div className="text-muted-pp text-truncate" style={{ fontSize: "0.82rem" }}>
                {openIncidents.map((i) => i.monitor_name).join(", ")} —{" "}
                {openIncidents[0].failure_reason || "Service unreachable"}
              </div>
            </div>
          </div>
          <button
            type="button"
            className="btn-pp btn-pp-danger btn-pp-sm flex-shrink-0"
            onClick={() => navigate("/incidents")}
          >
            View incidents
          </button>
        </div>
      )}

      {/* Summary Stat Cards */}
      <div className="row g-3 mb-4">
        {summary.loading ? (
          Array.from({ length: 4 }).map((_, i) => (
            <div className="col-6 col-lg-3" key={i}>
              <StatCardSkeleton />
            </div>
          ))
        ) : (
          <>
            <div className="col-6 col-lg-3">
              <StatCard
                index={0}
                label="Monitors up"
                value={sumData?.monitors_up ?? 0}
                suffix={sumData?.monitors_total ? ` / ${sumData.monitors_total}` : ""}
                icon={CheckCircleIcon}
                tone={sumData?.monitors_down > 0 ? "warning" : "success"}
                meta={
                  sumData?.monitors_paused
                    ? `${sumData.monitors_paused} paused`
                    : `${sumData?.monitors_down ?? 0} down right now`
                }
              />
            </div>
            <div className="col-6 col-lg-3">
              <StatCard
                index={1}
                label="30-day uptime"
                value={sumData?.uptime_30d}
                decimals={2}
                suffix="%"
                icon={ActivityIcon}
                tone={
                  sumData?.uptime_30d == null
                    ? "default"
                    : sumData.uptime_30d >= 99.5
                      ? "success"
                      : sumData.uptime_30d >= 98
                        ? "warning"
                        : "danger"
                }
                meta={`${sumData?.checks_30d ?? 0} checks logged`}
              />
            </div>
            <div className="col-6 col-lg-3">
              <StatCard
                index={2}
                label="Avg response"
                value={sumData?.avg_response_ms}
                decimals={0}
                suffix="ms"
                icon={ClockIcon}
                meta={
                  sumData?.anomalies_24h > 0
                    ? `${sumData.anomalies_24h} anomalies in 24h`
                    : "Normal latency range"
                }
              />
            </div>
            <div className="col-6 col-lg-3">
              <StatCard
                index={3}
                label="Open incidents"
                value={sumData?.open_incidents ?? 0}
                icon={AlertTriangleIcon}
                tone={sumData?.open_incidents > 0 ? "danger" : "success"}
                meta={
                  sumData?.monitors_at_risk > 0
                    ? `${sumData.monitors_at_risk} monitor(s) elevated risk`
                    : "All endpoints stable"
                }
              />
            </div>
          </>
        )}
      </div>

      {/* Status breakdown strip */}
      {!summary.loading && sumData && sumData.monitors_total > 0 && (
        <div className="pp-card p-4 mb-4 d-flex flex-column flex-md-row align-items-md-center justify-content-between gap-4 stagger-item" style={{ "--stagger-i": 4 }}>
          <div>
            <h2 style={{ fontSize: "0.98rem" }}>Fleet health distribution</h2>
            <p className="text-muted-pp mb-0 mt-1" style={{ fontSize: "0.84rem", maxWidth: 420 }}>
              Real-time status breakdown across all configured HTTP monitors.
              {sumData.anomalies_24h > 0
                ? ` ${sumData.anomalies_24h} latency spike${sumData.anomalies_24h > 1 ? "s" : ""} flagged in the past 24 hours.`
                : " No statistical latency anomalies detected in the past 24 hours."}
            </p>
          </div>
          <DonutChart
            size={110}
            thickness={14}
            centerLabel="monitors"
            centerValue={sumData.monitors_total}
            segments={[
              { label: "Up", value: sumData.monitors_up, color: "var(--success)" },
              { label: "Down", value: sumData.monitors_down, color: "var(--danger)" },
              { label: "Paused", value: sumData.monitors_paused, color: "var(--text-subtle)" },
              {
                label: "Pending",
                value: Math.max(
                  0,
                  sumData.monitors_total -
                    sumData.monitors_up -
                    sumData.monitors_down -
                    sumData.monitors_paused
                ),
                color: "var(--warning)",
              },
            ]}
          />
        </div>
      )}

      {/* Monitors list card */}
      <div className="pp-card overflow-hidden">
        <div
          className="d-flex flex-column flex-md-row align-items-md-center justify-content-between gap-3 px-4 py-3"
          style={{ borderBottom: "1px solid var(--border)" }}
        >
          <div className="d-flex align-items-center gap-2">
            <h2 style={{ fontSize: "1rem" }}>Monitors</h2>
            <span className="pp-badge font-mono-num">{monitors.data?.count ?? 0}</span>
          </div>

          <div className="d-flex flex-wrap align-items-center gap-2">
            <div className="position-relative">
              <span
                className="position-absolute top-50 translate-middle-y text-subtle-pp"
                style={{ left: 10, pointerEvents: "none" }}
              >
                <SearchIcon size={14} />
              </span>
              <input
                type="search"
                className="form-control form-control-sm"
                style={{ paddingLeft: 32, minWidth: 200 }}
                placeholder="Search monitors..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                aria-label="Search monitors"
              />
            </div>
            <select
              className="form-select form-select-sm"
              style={{ width: "auto", minWidth: 126 }}
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              aria-label="Filter by status"
            >
              <option value="">All statuses</option>
              <option value="UP">Up</option>
              <option value="DOWN">Down</option>
              <option value="PAUSED">Paused</option>
              <option value="UNKNOWN">Pending</option>
            </select>
          </div>
        </div>

        {monitors.error ? (
          <div className="p-4 text-center" style={{ color: "var(--danger)" }}>
            {monitors.error}
          </div>
        ) : monitors.loading ? (
          <div className="monitor-list">
            {Array.from({ length: 4 }).map((_, i) => (
              <MonitorRowSkeleton key={i} />
            ))}
          </div>
        ) : monitorList.length === 0 ? (
          <EmptyState
            icon={ActivityIcon}
            title={search || statusFilter ? "No matching monitors" : "No monitors yet"}
            description={
              search || statusFilter
                ? "Try clearing your search or status filter."
                : "Add your first HTTP endpoint to begin tracking uptime, latency anomalies, and incidents."
            }
            actionLabel={search || statusFilter ? undefined : "Add your first monitor"}
            onAction={search || statusFilter ? undefined : onAddMonitor}
          />
        ) : (
          <div className="monitor-list">
            {monitorList.map((mon, idx) => (
              <MonitorRow
                key={mon.id}
                monitor={mon}
                index={idx}
                onSelect={(id) => navigate(`/monitors/${id}`)}
              />
            ))}
          </div>
        )}
      </div>

      <div className="d-flex justify-content-end mt-3 text-subtle-pp font-mono-num" style={{ fontSize: "0.74rem" }}>
        Auto-refreshes every 15s
      </div>
    </div>
  );
}
