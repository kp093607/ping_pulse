export default function Sparkline({ points = [], status = "UP", width = 112, height = 28 }) {
  if (!points || points.length < 2) {
    return (
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
        <line
          x1="2"
          y1={height / 2}
          x2={width - 2}
          y2={height / 2}
          stroke="var(--border-strong)"
          strokeWidth="1.5"
          strokeDasharray="3 3"
        />
      </svg>
    );
  }

  const values = points.map((p) => Number(p.ms) || 0);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = Math.max(max - min, 1);
  const padY = 4;

  const coords = values.map((v, idx) => {
    const x = (idx / (values.length - 1)) * width;
    const y = height - padY - ((v - min) / span) * (height - padY * 2);
    return [x, y];
  });

  const path = coords
    .map(([x, y], i) => `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`)
    .join(" ");

  const stroke =
    status === "DOWN"
      ? "var(--danger)"
      : status === "PAUSED"
        ? "var(--text-subtle)"
        : "var(--accent)";

  return (
    <svg
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      className="d-block"
      aria-label="Recent latency trend"
    >
      <path d={path} fill="none" stroke={stroke} strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
      {points.map((p, i) =>
        p.anom ? (
          <circle
            key={i}
            cx={coords[i][0]}
            cy={coords[i][1]}
            r="2.4"
            fill="var(--warning)"
          />
        ) : null
      )}
    </svg>
  );
}
