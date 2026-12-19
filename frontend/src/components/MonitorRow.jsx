import { formatMs, formatRelativeTime, formatUptime } from "../utils/format";
import { ChevronRightIcon, LockIcon } from "./icons";
import RiskBadge from "./RiskBadge";
import Sparkline from "./Sparkline";
import StatusDot from "./StatusDot";

export default function MonitorRow({ monitor, index = 0, onSelect }) {
  const sslWarn =
    monitor.ssl_days_remaining !== null &&
    monitor.ssl_days_remaining !== undefined &&
    monitor.ssl_days_remaining < 14;

  return (
    <div
      className="monitor-row stagger-item"
      style={{ "--stagger-i": index }}
      onClick={() => onSelect(monitor.id)}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          onSelect(monitor.id);
        }
      }}
    >
      <div className="d-flex align-items-center gap-3 min-w-0">
        <StatusDot status={monitor.current_status} />
        <div className="min-w-0">
          <div className="d-flex align-items-center gap-2 flex-wrap">
            <span className="monitor-name">{monitor.name}</span>
            {monitor.in_maintenance && (
              <span className="pp-badge pp-badge-accent">Maintenance</span>
            )}
            {sslWarn && (
              <span className="pp-badge pp-badge-warning">
                <LockIcon size={11} />
                SSL {monitor.ssl_days_remaining}d
              </span>
            )}
          </div>
          <div className="monitor-url">{monitor.url}</div>
        </div>
      </div>

      <div className="monitor-col-spark">
        <Sparkline points={monitor.sparkline} status={monitor.current_status} />
      </div>

      <div className="text-end text-sm-start">
        <div
          className="font-mono-num fw-medium"
          style={{
            color:
              monitor.uptime_percent === null
                ? "var(--text-muted)"
                : monitor.uptime_percent < 99
                  ? "var(--danger)"
                  : monitor.uptime_percent < 99.8
                    ? "var(--warning)"
                    : "var(--success)",
          }}
        >
          {formatUptime(monitor.uptime_percent)}
        </div>
        <div className="text-subtle-pp" style={{ fontSize: "0.72rem" }}>
          30d uptime
        </div>
      </div>

      <div className="monitor-col-latency">
        <div className="font-mono-num fw-medium">{formatMs(monitor.last_response_ms)}</div>
        <div className="text-subtle-pp" style={{ fontSize: "0.72rem" }}>
          {formatRelativeTime(monitor.last_checked)}
        </div>
      </div>

      <div className="monitor-col-risk">
        <RiskBadge level={monitor.risk_level} />
      </div>

      <div className="d-none d-sm-flex justify-content-end text-subtle-pp">
        <ChevronRightIcon size={16} />
      </div>
    </div>
  );
}
