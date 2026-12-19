import { PulseLogoIcon } from "../components/icons";

export default function AuthVisual() {
  return (
    <div className="auth-visual">
      <div className="pp-brand">
        <span className="pp-brand-mark">
          <PulseLogoIcon size={17} />
        </span>
        <span>PingPulse</span>
      </div>

      <div className="my-auto py-5">
        <h2 style={{ fontSize: "2rem", letterSpacing: "-0.035em", lineHeight: 1.15, maxWidth: 420 }}>
          Know before your users notice.
        </h2>
        <p className="text-muted-pp mt-3 mb-4" style={{ maxWidth: 400, fontSize: "0.95rem" }}>
          Continuous HTTP monitoring, smart anomaly detection, SSL warnings, and instant incident
          alerts — in one calm, focused console.
        </p>

        {/* Animated live pulse trace SVG */}
        <div
          className="p-4 rounded-3"
          style={{
            background: "var(--surface-elevated)",
            border: "1px solid var(--border)",
            maxWidth: 460,
          }}
        >
          <div className="d-flex align-items-center justify-content-between mb-3">
            <span className="d-inline-flex align-items-center gap-2 font-mono-num" style={{ fontSize: "0.78rem", color: "var(--success)" }}>
              <span className="status-dot-wrap status-up">
                <span className="status-dot-ring" />
                <span className="status-dot-core" />
              </span>
              All systems operational
            </span>
            <span className="font-mono-num text-muted-pp" style={{ fontSize: "0.75rem" }}>
              99.98% uptime
            </span>
          </div>
          <svg viewBox="0 0 420 90" className="w-100 d-block" aria-hidden="true">
            <line x1="0" y1="45" x2="420" y2="45" stroke="var(--chart-grid)" strokeDasharray="3 4" />
            <path
              d="M0 52 L60 52 L78 52 L92 18 L108 72 L122 44 L138 52 L210 52 L226 52 L240 24 L254 68 L268 45 L284 52 L352 52 L366 30 L380 62 L394 52 L420 52"
              fill="none"
              stroke="var(--border-strong)"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
            <path
              d="M0 52 L60 52 L78 52 L92 18 L108 72 L122 44 L138 52 L210 52 L226 52 L240 24 L254 68 L268 45 L284 52 L352 52 L366 30 L380 62 L394 52 L420 52"
              fill="none"
              stroke="var(--accent)"
              strokeWidth="2.4"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="pulse-trace"
            />
          </svg>
          <div className="d-flex justify-content-between mt-3 pt-3 font-mono-num text-subtle-pp" style={{ borderTop: "1px solid var(--border)", fontSize: "0.74rem" }}>
            <span>p95 142ms</span>
            <span>z-score anomaly guard</span>
            <span>90d retention</span>
          </div>
        </div>
      </div>

      <div className="text-subtle-pp" style={{ fontSize: "0.78rem" }}>
        Built with Django, DRF, SQLite, MongoDB &amp; React.
      </div>
    </div>
  );
}
