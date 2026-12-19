import { formatDateTime, formatDuration, formatRelativeTime } from "../utils/format";

export default function IncidentItem({ incident, onOpenMonitor }) {
  const isOpen = incident.status === "open";
  return (
    <div className="incident-item">
      <span className={`incident-item-node ${isOpen ? "open" : "resolved"}`} aria-hidden="true" />
      <div className="d-flex flex-column flex-md-row align-items-md-start justify-content-between gap-2">
        <div className="min-w-0">
          <div className="d-flex align-items-center gap-2 flex-wrap">
            <span className={`pp-badge ${isOpen ? "pp-badge-danger" : "pp-badge-success"}`}>
              {isOpen ? "Open" : "Resolved"}
            </span>
            {onOpenMonitor ? (
              <button
                type="button"
                className="btn btn-link p-0 text-decoration-none fw-medium"
                style={{ color: "var(--text)", fontSize: "0.94rem" }}
                onClick={() => onOpenMonitor(incident.monitor_id)}
              >
                {incident.monitor_name}
              </button>
            ) : (
              <span className="fw-medium" style={{ fontSize: "0.94rem" }}>
                {incident.monitor_name}
              </span>
            )}
          </div>
          <div className="mt-2 font-mono-num" style={{ fontSize: "0.82rem", color: isOpen ? "var(--danger)" : "var(--text-muted)" }}>
            {incident.failure_reason || "Service check failed"}
          </div>
          {incident.summary && (
            <div className="text-muted-pp mt-1" style={{ fontSize: "0.82rem" }}>
              {incident.summary}
            </div>
          )}
        </div>

        <div className="text-md-end flex-shrink-0">
          <div className="font-mono-num fw-medium" style={{ fontSize: "0.85rem" }}>
            {formatDuration(incident.duration_seconds)}
          </div>
          <div className="text-subtle-pp font-mono-num" style={{ fontSize: "0.74rem" }}>
            Started {formatDateTime(incident.started_at)}
          </div>
          <div className="text-subtle-pp" style={{ fontSize: "0.72rem" }}>
            {isOpen ? `Ongoing (${formatRelativeTime(incident.started_at)})` : `Resolved ${formatDateTime(incident.resolved_at)}`}
          </div>
        </div>
      </div>
    </div>
  );
}
