import EmptyState from "../components/EmptyState";
import { GlobeIcon } from "../components/icons";

export default function NotFound({ navigate }) {
  return (
    <div className="container-pp page-enter">
      <div className="pp-card">
        <EmptyState
          icon={GlobeIcon}
          title="Page not found"
          description="The route you requested does not exist."
          actionLabel="Back to dashboard"
          onAction={() => navigate("/dashboard")}
        />
      </div>
    </div>
  );
}
