export default function StatusDot({ status = "UNKNOWN", label = false }) {
  const normalized = (status || "UNKNOWN").toUpperCase();
  const cls =
    normalized === "UP"
      ? "status-up"
      : normalized === "DOWN"
        ? "status-down"
        : normalized === "PAUSED"
          ? "status-paused"
          : "status-unknown";

  const text =
    normalized === "UP"
      ? "Up"
      : normalized === "DOWN"
        ? "Down"
        : normalized === "PAUSED"
          ? "Paused"
          : "Pending";

  return (
    <span className="d-inline-flex align-items-center gap-2">
      <span className={`status-dot-wrap ${cls}`} aria-label={`Status: ${text}`}>
        <span className="status-dot-ring" />
        <span className="status-dot-core" />
      </span>
      {label && <span className="small fw-medium">{text}</span>}
    </span>
  );
}
