import { useState } from "react";

/**
 * Hand-built SVG Donut chart with hover segment highlight and tooltip.
 */
export default function DonutChart({ segments = [], size = 128, thickness = 16, centerLabel, centerValue }) {
  const [hovered, setHovered] = useState(null);
  const total = segments.reduce((sum, s) => sum + (Number(s.value) || 0), 0);
  const radius = (size - thickness) / 2;
  const circumference = 2 * Math.PI * radius;
  const cx = size / 2;
  const cy = size / 2;

  let offsetAcc = 0;
  const arcs = segments
    .filter((s) => s.value > 0)
    .map((seg) => {
      const frac = total > 0 ? seg.value / total : 0;
      const len = frac * circumference;
      const arc = { ...seg, dasharray: `${len} ${circumference - len}`, dashoffset: -offsetAcc };
      offsetAcc += len;
      return arc;
    });

  const active = hovered !== null ? arcs[hovered] : null;

  return (
    <div className="d-inline-flex align-items-center gap-3">
      <div className="position-relative" style={{ width: size, height: size }}>
        <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img" aria-label="Status distribution">
          <circle
            cx={cx}
            cy={cy}
            r={radius}
            fill="none"
            stroke="var(--surface-elevated)"
            strokeWidth={thickness}
          />
          <g transform={`rotate(-90 ${cx} ${cy})`}>
            {arcs.map((arc, i) => (
              <circle
                key={arc.label}
                cx={cx}
                cy={cy}
                r={radius}
                fill="none"
                stroke={arc.color}
                strokeWidth={hovered === i ? thickness + 3 : thickness}
                strokeDasharray={arc.dasharray}
                strokeDashoffset={arc.dashoffset}
                style={{
                  cursor: "pointer",
                  transition: "stroke-width 150ms ease, opacity 150ms ease",
                  opacity: hovered !== null && hovered !== i ? 0.55 : 1,
                }}
                onMouseEnter={() => setHovered(i)}
                onMouseLeave={() => setHovered(null)}
              />
            ))}
          </g>
        </svg>
        <div
          className="position-absolute top-50 start-50 translate-middle text-center"
          style={{ pointerEvents: "none" }}
        >
          <div className="font-mono-num fw-semibold" style={{ fontSize: "1.1rem", lineHeight: 1.1 }}>
            {active ? active.value : centerValue ?? total}
          </div>
          <div className="text-subtle-pp" style={{ fontSize: "0.68rem" }}>
            {active ? active.label : centerLabel ?? "total"}
          </div>
        </div>
      </div>

      <div className="d-flex flex-column gap-1" style={{ fontSize: "0.8rem" }}>
        {segments.map((seg) => (
          <div key={seg.label} className="d-flex align-items-center justify-content-between gap-3">
            <span className="d-inline-flex align-items-center gap-2 text-muted-pp">
              <span
                style={{
                  width: 8,
                  height: 8,
                  borderRadius: "50%",
                  background: seg.color,
                  display: "inline-block",
                }}
              />
              {seg.label}
            </span>
            <span className="font-mono-num fw-medium">{seg.value}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
