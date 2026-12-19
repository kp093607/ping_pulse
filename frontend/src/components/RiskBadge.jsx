export default function RiskBadge({ level = "HEALTHY" }) {
  const key = (level || "HEALTHY").toUpperCase();
  if (key === "AT_RISK") {
    return <span className="pp-badge pp-badge-danger">At Risk</span>;
  }
  if (key === "WARNING") {
    return <span className="pp-badge pp-badge-warning">Warning</span>;
  }
  return <span className="pp-badge pp-badge-success">Healthy</span>;
}
