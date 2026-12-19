import { useState } from "react";
import { formatDateTime, formatMs, formatUptime } from "../utils/format";

/**
 * Renders either 90 individual checks (monitor detail) or 90 daily bars (status page).
 */
export default function UptimeStrip({ items = [], mode = "checks", totalSlots = 90 }) {
  const [hovered, setHovered] = useState(null);

  // Pad leading slots with no_data so strip always has consistent width
  const padCount = Math.max(0, totalSlots - items.length);
  const padded = [
    ...Array.from({ length: padCount }, () => ({ _empty: true })),
    ...items.slice(-totalSlots),
  ];

  const getBarClass = (item) => {
    if (item._empty) return "no_data";
    if (mode === "days") return item.status || "no_data";
    if (item.in_maintenance) return "maintenance";
    if (!item.is_up) return "down";
    if (item.is_anomaly) return "degraded";
    return "up";
  };

  const tooltipLeft =
    hovered !== null ? Math.min(92, Math.max(8, ((hovered.index + 0.5) / padded.length) * 100)) : 0;

  return (
    <div className="position-relative">
      <div
        className="uptime-strip"
        onMouseLeave={() => setHovered(null)}
        role="img"
        aria-label={mode === "days" ? "90-day uptime history" : "Recent checks uptime strip"}
      >
        {padded.map((item, idx) => (
          <button
            key={idx}
            type="button"
            className={`uptime-bar ${getBarClass(item)}`}
            style={{ "--bar-i": idx }}
            onMouseEnter={() => setHovered({ item, index: idx })}
            onFocus={() => setHovered({ item, index: idx })}
            onBlur={() => setHovered(null)}
            aria-label={
              item._empty
                ? "No check recorded"
                : mode === "days"
                  ? `${item.date}: ${formatUptime(item.uptime_percent)}`
                  : `${formatDateTime(item.checked_at)}: ${item.is_up ? "Up" : "Down"}`
            }
          />
        ))}
      </div>

      {hovered && (
        <div className="strip-tooltip" style={{ left: `${tooltipLeft}%` }}>
          {hovered.item._empty ? (
            <span className="text-muted-pp">No data</span>
          ) : mode === "days" ? (
            <div className="d-flex flex-column gap-1">
              <span className="font-mono-num fw-medium">{hovered.item.date}</span>
              <span className="text-muted-pp">
                {hovered.item.status === "no_data"
                  ? "No checks"
                  : hovered.item.status === "maintenance"
                    ? "Maintenance window"
                    : `${formatUptime(hovered.item.uptime_percent)} uptime (${hovered.item.checks} checks)`}
              </span>
            </div>
          ) : (
            <div className="d-flex flex-column gap-1">
              <span className="font-mono-num fw-medium">
                {formatDateTime(hovered.item.checked_at)}
              </span>
              <span
                style={{
                  color: hovered.item.in_maintenance
                    ? "var(--accent)"
                    : !hovered.item.is_up
                      ? "var(--danger)"
                      : hovered.item.is_anomaly
                        ? "var(--warning)"
                        : "var(--success)",
                }}
              >
                {hovered.item.in_maintenance
                  ? "Maintenance"
                  : !hovered.item.is_up
                    ? `Failed${hovered.item.error ? ` · ${hovered.item.error}` : ""}`
                    : hovered.item.is_anomaly
                      ? `Slow anomaly · ${formatMs(hovered.item.response_time_ms)}`
                      : `HTTP ${hovered.item.status_code ?? "—"} · ${formatMs(hovered.item.response_time_ms)}`}
              </span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
