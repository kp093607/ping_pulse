import EmptyState from "../components/EmptyState";
import IncidentItem from "../components/IncidentItem";
import { SkeletonLine } from "../components/Skeleton";
import StatusDot from "../components/StatusDot";
import UptimeStrip from "../components/UptimeStrip";
import {
  AlertTriangleIcon,
  CheckCircleIcon,
  MoonIcon,
  PulseLogoIcon,
  SunIcon,
} from "../components/icons";
import { useFetch } from "../hooks/useFetch";
import { usePolling } from "../hooks/usePolling";
import { formatDateTime, formatMs, formatUptime } from "../utils/format";

export default function StatusPage({ username, theme, onToggleTheme, navigate, isAuthenticated }) {
  const { data, loading, error, refetch } = useFetch(`/status/${username}/`, { auth: false });

  usePolling(() => refetch({ silent: true }), 30000, true);

  const overall = data?.overall_status || "operational";
  const monitors = data?.monitors || [];
  const incidents = data?.recent_incidents || [];

  return (
    <div className="min-vh-100 d-flex flex-column">
      <header className="pp-navbar">
        <div className="container-pp pp-navbar-inner">
          <div className="d-flex align-items-center gap-3">
            <a
              href={isAuthenticated ? "#/dashboard" : "#/login"}
              className="pp-brand"
              onClick={(e) => {
                e.preventDefault();
                navigate(isAuthenticated ? "/dashboard" : "/login");
              }}
            >
              <span className="pp-brand-mark">
                <PulseLogoIcon size={17} />
              </span>
              <span>PingPulse Status</span>
            </a>
            <span className="pp-badge font-mono-num">@{username}</span>
          </div>

          <div className="d-flex align-items-center gap-2">
            <button
              type="button"
              className="btn-pp btn-pp-ghost btn-icon"
              onClick={onToggleTheme}
              aria-label="Toggle theme"
            >
              {theme === "dark" ? <SunIcon size={16} /> : <MoonIcon size={16} />}
            </button>
            <button
              type="button"
              className="btn-pp btn-pp-secondary btn-pp-sm"
              onClick={() => navigate(isAuthenticated ? "/dashboard" : "/login")}
            >
              {isAuthenticated ? "Dashboard" : "Sign in"}
            </button>
          </div>
        </div>
      </header>

      <main className="app-main">
        <div className="container-pp page-enter" style={{ maxWidth: 920 }}>
          {loading ? (
            <div className="d-flex flex-column gap-4">
              <SkeletonLine height={80} />
              <SkeletonLine height={140} />
              <SkeletonLine height={140} />
            </div>
          ) : error || !data ? (
            <div className="pp-card">
              <EmptyState
                title="Status page not found"
                description={error || `No public status page exists for "${username}".`}
              />
            </div>
          ) : (
            <>
              {/* Overall Status Banner */}
              <div className={`status-banner ${overall} mb-4`}>
                <div className="d-flex align-items-center gap-3">
                  <span
                    style={{
                      color:
                        overall === "operational"
                          ? "var(--success)"
                          : overall === "degraded"
                            ? "var(--warning)"
                            : "var(--danger)",
                    }}
                  >
                    {overall === "operational" ? (
                      <CheckCircleIcon size={24} />
                    ) : (
                      <AlertTriangleIcon size={24} />
                    )}
                  </span>
                  <div>
                    <h1 style={{ fontSize: "1.25rem" }}>{data.overall_label}</h1>
                    <div className="text-muted-pp font-mono-num" style={{ fontSize: "0.78rem" }}>
                      Updated {formatDateTime(data.updated_at)}
                    </div>
                  </div>
                </div>
              </div>

              {/* Per-monitor 90-day uptime bars */}
              <div className="pp-card overflow-hidden mb-4">
                <div className="px-4 py-3" style={{ borderBottom: "1px solid var(--border)" }}>
                  <h2 style={{ fontSize: "1rem" }}>Services</h2>
                </div>
                {monitors.length === 0 ? (
                  <div className="p-4 text-center text-muted-pp">No active services listed.</div>
                ) : (
                  monitors.map((m) => (
                    <div
                      key={m.id}
                      className="p-4"
                      style={{ borderBottom: "1px solid var(--border)" }}
                    >
                      <div className="d-flex align-items-center justify-content-between gap-2 mb-3">
                        <div className="d-flex align-items-center gap-2">
                          <StatusDot status={m.current_status} />
                          <span className="fw-medium" style={{ fontSize: "0.96rem" }}>
                            {m.name}
                          </span>
                        </div>
                        <div className="d-flex align-items-center gap-3 font-mono-num" style={{ fontSize: "0.82rem" }}>
                          <span className="text-muted-pp">{formatMs(m.last_response_ms)}</span>
                          <span
                            style={{
                              color:
                                m.uptime_90d == null
                                  ? "var(--text-muted)"
                                  : m.uptime_90d >= 99.5
                                    ? "var(--success)"
                                    : m.uptime_90d >= 95
                                      ? "var(--warning)"
                                      : "var(--danger)",
                            }}
                          >
                            {formatUptime(m.uptime_90d)}
                          </span>
                        </div>
                      </div>
                      <UptimeStrip items={m.daily_bars || []} mode="days" totalSlots={90} />
                      <div className="d-flex justify-content-between mt-2 text-subtle-pp" style={{ fontSize: "0.72rem" }}>
                        <span>90 days ago</span>
                        <span>Today</span>
                      </div>
                    </div>
                  ))
                )}
              </div>

              {/* Recent Incidents */}
              <div className="pp-card overflow-hidden">
                <div className="px-4 py-3" style={{ borderBottom: "1px solid var(--border)" }}>
                  <h2 style={{ fontSize: "1rem" }}>Recent incidents</h2>
                </div>
                {incidents.length === 0 ? (
                  <div className="p-4 text-center text-muted-pp" style={{ fontSize: "0.875rem" }}>
                    No recent incidents reported.
                  </div>
                ) : (
                  incidents.map((inc) => <IncidentItem key={inc.id} incident={inc} />)
                )}
              </div>
            </>
          )}
        </div>
      </main>
    </div>
  );
}
