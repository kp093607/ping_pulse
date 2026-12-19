import { useCountUp } from "../hooks/useCountUp";

export default function StatCard({
  label,
  value,
  suffix = "",
  decimals = 0,
  meta,
  icon,
  tone = "default",
  index = 0,
}) {
  const animated = useCountUp(value, { decimals });
  const IconComp = icon;

  const valueColor =
    tone === "success"
      ? "var(--success)"
      : tone === "danger"
        ? "var(--danger)"
        : tone === "warning"
          ? "var(--warning)"
          : "var(--text)";

  return (
    <div
      className="stat-card stagger-item h-100"
      style={{ "--stagger-i": index }}
    >
      <div className="stat-label">
        <span>{label}</span>
        {IconComp && (
          <span style={{ color: "var(--text-subtle)" }}>
            <IconComp size={15} />
          </span>
        )}
      </div>
      <div className="stat-value" style={{ color: valueColor }}>
        {animated === null ? "—" : `${decimals > 0 ? animated.toFixed(decimals) : animated}${suffix}`}
      </div>
      {meta && <div className="stat-meta">{meta}</div>}
    </div>
  );
}
