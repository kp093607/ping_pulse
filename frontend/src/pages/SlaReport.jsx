import { useState } from "react";
import EmptyState from "../components/EmptyState";
import { AlertTriangleIcon, FileTextIcon, PrinterIcon } from "../components/icons";
import { StatCardSkeleton } from "../components/Skeleton";
import { useFetch } from "../hooks/useFetch";
import { formatDateTime, formatMs, formatUptime } from "../utils/format";

function currentMonthValue() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

export default function SlaReport({ navigate }) {
  const [month, setMonth] = useState(currentMonthValue);
  const { data, loading, error } = useFetch(`/reports/sla/?month=${month}`);

  const monitors = data?.monitors || [];

  return (
    <div className="container-pp page-enter">
      <div className="d-flex flex-column flex-sm-row align-items-sm-end justify-content-between gap-3 mb-4">
        <div>
          <h1 className="page-title">SLA report</h1>
          <p className="page-subtitle mb-0">
            Monthly availability summary, downtime totals, and mean time to recovery.
          </p>
        </div>

        <div className="d-flex align-items-center gap-2 no-print">
          <input
            type="month"
            className="form-control form-control-sm font-mono-num"
            style={{ width: 168 }}
            value={month}
            onChange={(e) => setMonth(e.target.value)}
            aria-label="Select report month"
          />
          <button
            type="button"
            className="btn-pp btn-pp-primary btn-pp-sm"
            onClick={() => window.print()}
          >
            <PrinterIcon size={14} />
            <span>Download PDF</span>
          </button>
        </div>
      </div>

      {data && data.mongo_available === false && (
        <div className="info-banner no-print">
          <AlertTriangleIcon size={16} style={{ color: "var(--warning)" }} />
          <span>MongoDB is offline. Check counts and uptime percentages require MongoDB logs.</span>
        </div>
      )}

      {error ? (
        <div className="pp-card p-4 text-center" style={{ color: "var(--danger)" }}>
          {error}
        </div>
      ) : loading ? (
        <div className="row g-3 mb-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <div className="col-6 col-lg-3" key={i}>
              <StatCardSkeleton />
            </div>
          ))}
        </div>
      ) : (
        <>
          <div className="row g-3 mb-4">
            <div className="col-6 col-lg-3">
              <div className="stat-card h-100">
                <div className="stat-label">Overall uptime</div>
                <div
                  className="stat-value"
                  style={{
                    color:
                      data?.overall_uptime_percent == null
                        ? "var(--text)"
                        : data.overall_uptime_percent >= 99.5
                          ? "var(--success)"
                          : "var(--warning)",
                  }}
                >
                  {formatUptime(data?.overall_uptime_percent)}
                </div>
                <div className="stat-meta">{data?.total_checks ?? 0} counted checks</div>
              </div>
            </div>
            <div className="col-6 col-lg-3">
              <div className="stat-card h-100">
                <div className="stat-label">Total downtime</div>
                <div className="stat-value">
                  {data?.total_downtime_minutes ?? 0}
                  <span style={{ fontSize: "1rem", fontWeight: 400, marginLeft: 4 }}>min</span>
                </div>
                <div className="stat-meta">Reporting period {data?.month}</div>
              </div>
            </div>
            <div className="col-6 col-lg-3">
              <div className="stat-card h-100">
                <div className="stat-label">Incidents</div>
                <div
                  className="stat-value"
                  style={{ color: data?.incident_count > 0 ? "var(--danger)" : "var(--success)" }}
                >
                  {data?.incident_count ?? 0}
                </div>
                <div className="stat-meta">3-failure threshold</div>
              </div>
            </div>
            <div className="col-6 col-lg-3">
              <div className="stat-card h-100">
                <div className="stat-label">MTTR</div>
                <div className="stat-value">
                  {data?.mttr_minutes ?? 0}
                  <span style={{ fontSize: "1rem", fontWeight: 400, marginLeft: 4 }}>min</span>
                </div>
                <div className="stat-meta">Mean time to recovery</div>
              </div>
            </div>
          </div>

          <div className="pp-card overflow-hidden">
            <div
              className="d-flex align-items-center justify-content-between px-4 py-3"
              style={{ borderBottom: "1px solid var(--border)" }}
            >
              <h2 style={{ fontSize: "1rem" }}>Per-monitor SLA breakdown</h2>
              <span className="font-mono-num text-subtle-pp" style={{ fontSize: "0.75rem" }}>
                Generated {formatDateTime(data?.generated_at)}
              </span>
            </div>
            {monitors.length === 0 ? (
              <EmptyState
                icon={FileTextIcon}
                title="No monitors configured"
                description="Add monitors to include them in monthly SLA reports."
              />
            ) : (
              <div className="table-responsive">
                <table className="pp-table">
                  <thead>
                    <tr>
                      <th>Monitor</th>
                      <th>Uptime</th>
                      <th>Checks</th>
                      <th>Avg Latency</th>
                      <th>Downtime</th>
                      <th>Incidents</th>
                    </tr>
                  </thead>
                  <tbody>
                    {monitors.map((m) => (
                      <tr key={m.monitor_id}>
                        <td>
                          <button
                            type="button"
                            className="btn btn-link p-0 text-decoration-none fw-medium text-start"
                            style={{ color: "var(--text)" }}
                            onClick={() => navigate(`/monitors/${m.monitor_id}`)}
                          >
                            {m.name}
                          </button>
                          <div className="font-mono-num text-subtle-pp" style={{ fontSize: "0.74rem" }}>
                            {m.url}
                          </div>
                        </td>
                        <td
                          className="font-mono-num fw-medium"
                          style={{
                            color:
                              m.uptime_percent == null
                                ? "var(--text-muted)"
                                : m.uptime_percent >= 99.5
                                  ? "var(--success)"
                                  : m.uptime_percent >= 98
                                    ? "var(--warning)"
                                    : "var(--danger)",
                          }}
                        >
                          {formatUptime(m.uptime_percent)}
                        </td>
                        <td className="font-mono-num">{m.checks}</td>
                        <td className="font-mono-num">{formatMs(m.avg_ms)}</td>
                        <td className="font-mono-num">{m.downtime_minutes} min</td>
                        <td className="font-mono-num">{m.incidents}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
