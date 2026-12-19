import { useMemo, useRef, useState } from "react";
import { formatChartTick, formatDateTime, formatMs, formatUptime } from "../utils/format";

/**
 * Hand-built responsive SVG latency area chart with animated line draw,
 * anomaly markers, crosshair, and cursor-tracking tooltip.
 */
export default function LatencyChart({ points = [], rangeKey = "24h", height = 240 }) {
  const wrapRef = useRef(null);
  const [hoverIdx, setHoverIdx] = useState(null);

  const viewW = 820;
  const padL = 50;
  const padR = 16;
  const padT = 18;
  const padB = 30;
  const plotW = viewW - padL - padR;
  const plotH = height - padT - padB;

  const chart = useMemo(() => {
    if (!points || points.length === 0) return null;

    const vals = points.map((p) => Number(p.avg_ms) || 0);
    const maxRaw = Math.max(...vals, 10);
    const yMax = Math.ceil((maxRaw * 1.18) / 10) * 10;

    const xFor = (i) =>
      points.length === 1 ? padL + plotW / 2 : padL + (i / (points.length - 1)) * plotW;
    const yFor = (v) => padT + plotH - (Math.min(v, yMax) / yMax) * plotH;

    const coords = points.map((p, i) => ({
      x: xFor(i),
      y: yFor(Number(p.avg_ms) || 0),
      point: p,
    }));

    const linePath = coords
      .map((c, i) => `${i === 0 ? "M" : "L"}${c.x.toFixed(1)},${c.y.toFixed(1)}`)
      .join(" ");

    const areaPath =
      coords.length > 1
        ? `${linePath} L${coords[coords.length - 1].x.toFixed(1)},${(padT + plotH).toFixed(1)} L${coords[0].x.toFixed(1)},${(padT + plotH).toFixed(1)} Z`
        : "";

    const yTicks = [0, 0.33, 0.66, 1].map((t) => ({
      val: Math.round(yMax * t),
      y: padT + plotH - t * plotH,
    }));

    const xTickCount = Math.min(5, points.length);
    const xTicks = [];
    for (let i = 0; i < xTickCount; i++) {
      const idx = xTickCount === 1 ? 0 : Math.round((i / (xTickCount - 1)) * (points.length - 1));
      xTicks.push({ x: coords[idx].x, label: formatChartTick(points[idx].timestamp, rangeKey) });
    }

    return { coords, linePath, areaPath, yTicks, xTicks, yMax };
  }, [points, rangeKey, plotH, plotW]);

  if (!chart) {
    return (
      <div
        className="d-flex align-items-center justify-content-center text-muted-pp"
        style={{ height }}
      >
        No latency data for this range yet.
      </div>
    );
  }

  const handleMouseMove = (e) => {
    const rect = wrapRef.current?.getBoundingClientRect();
    if (!rect) return;
    const relX = ((e.clientX - rect.left) / rect.width) * viewW;
    let bestIdx = 0;
    let bestDist = Infinity;
    chart.coords.forEach((c, idx) => {
      const d = Math.abs(c.x - relX);
      if (d < bestDist) {
        bestDist = d;
        bestIdx = idx;
      }
    });
    setHoverIdx(bestIdx);
  };

  const active = hoverIdx !== null ? chart.coords[hoverIdx] : null;
  const activePct = active ? (active.x / viewW) * 100 : 0;
  const tooltipAlignRight = activePct > 68;

  return (
    <div
      ref={wrapRef}
      className="chart-wrap"
      onMouseMove={handleMouseMove}
      onMouseLeave={() => setHoverIdx(null)}
    >
      <svg
        key={`${rangeKey}-${points.length}`}
        viewBox={`0 0 ${viewW} ${height}`}
        className="w-100 d-block"
        role="img"
        aria-label={`Response latency chart for ${rangeKey}`}
      >
        <defs>
          <linearGradient id="ppAreaGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="var(--accent)" stopOpacity="0.32" />
            <stop offset="100%" stopColor="var(--accent)" stopOpacity="0.01" />
          </linearGradient>
        </defs>

        {/* Horizontal gridlines + Y labels */}
        {chart.yTicks.map((tick, i) => (
          <g key={i}>
            <line
              x1={padL}
              y1={tick.y}
              x2={viewW - padR}
              y2={tick.y}
              stroke="var(--chart-grid)"
              strokeDasharray={i === 0 ? "none" : "3 4"}
            />
            <text
              x={padL - 8}
              y={tick.y + 4}
              textAnchor="end"
              fill="var(--text-subtle)"
              fontSize="11"
              fontFamily="var(--font-mono)"
            >
              {tick.val}
            </text>
          </g>
        ))}

        {/* Area fill */}
        {chart.areaPath && (
          <path d={chart.areaPath} fill="url(#ppAreaGrad)" className="chart-area-fade" />
        )}

        {/* Line draw */}
        <path
          d={chart.linePath}
          fill="none"
          stroke="var(--accent)"
          strokeWidth="2.1"
          strokeLinecap="round"
          strokeLinejoin="round"
          pathLength="1"
          className="chart-line-draw"
        />

        {/* Anomaly markers */}
        {chart.coords.map((c, idx) =>
          c.point.has_anomaly ? (
            <g key={`anom-${idx}`}>
              <circle cx={c.x} cy={c.y} r="7" fill="var(--warning)" opacity="0.22" />
              <circle
                cx={c.x}
                cy={c.y}
                r="3.6"
                fill="var(--warning)"
                stroke="var(--surface)"
                strokeWidth="1.5"
              />
            </g>
          ) : null
        )}

        {/* Hover crosshair */}
        {active && (
          <g>
            <line
              x1={active.x}
              y1={padT}
              x2={active.x}
              y2={padT + plotH}
              stroke="var(--chart-crosshair)"
              strokeDasharray="3 3"
            />
            <circle
              cx={active.x}
              cy={active.y}
              r="5"
              fill={active.point.has_anomaly ? "var(--warning)" : "var(--accent)"}
              stroke="var(--surface)"
              strokeWidth="2"
            />
          </g>
        )}

        {/* X axis ticks */}
        {chart.xTicks.map((t, i) => (
          <text
            key={i}
            x={t.x}
            y={height - 8}
            textAnchor={i === 0 ? "start" : i === chart.xTicks.length - 1 ? "end" : "middle"}
            fill="var(--text-subtle)"
            fontSize="11"
            fontFamily="var(--font-mono)"
          >
            {t.label}
          </text>
        ))}
      </svg>

      {active && (
        <div
          className="chart-tooltip"
          style={
            tooltipAlignRight
              ? { right: `${100 - activePct + 2}%` }
              : { left: `${activePct + 2}%` }
          }
        >
          <div className="font-mono-num text-muted-pp mb-1" style={{ fontSize: "0.72rem" }}>
            {formatDateTime(active.point.timestamp)}
          </div>
          <div className="d-flex justify-content-between gap-3">
            <span className="text-muted-pp">Avg</span>
            <span className="font-mono-num fw-semibold">{formatMs(active.point.avg_ms)}</span>
          </div>
          <div className="d-flex justify-content-between gap-3">
            <span className="text-muted-pp">Max</span>
            <span className="font-mono-num">{formatMs(active.point.max_ms)}</span>
          </div>
          <div className="d-flex justify-content-between gap-3">
            <span className="text-muted-pp">Uptime</span>
            <span
              className="font-mono-num"
              style={{
                color:
                  active.point.uptime_percent !== null && active.point.uptime_percent < 100
                    ? "var(--danger)"
                    : "var(--success)",
              }}
            >
              {formatUptime(active.point.uptime_percent)}
            </span>
          </div>
          {active.point.has_anomaly && (
            <div className="mt-1 pt-1" style={{ borderTop: "1px solid var(--border)", color: "var(--warning)" }}>
              Unusual slowness ({active.point.anomaly_count})
            </div>
          )}
        </div>
      )}
    </div>
  );
}
