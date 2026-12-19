import { useState } from "react";
import EmptyState from "../components/EmptyState";
import IncidentItem from "../components/IncidentItem";
import SegmentedTabs from "../components/SegmentedTabs";
import { CheckCircleIcon } from "../components/icons";
import { SkeletonLine } from "../components/Skeleton";
import { useFetch } from "../hooks/useFetch";
import { usePolling } from "../hooks/usePolling";

const FILTER_OPTIONS = [
  { value: "", label: "All" },
  { value: "open", label: "Open" },
  { value: "resolved", label: "Resolved" },
];

export default function Incidents({ navigate }) {
  const [filter, setFilter] = useState("");
  const path = `/incidents/${filter ? `?status=${filter}` : ""}`;
  const { data, loading, error, refetch } = useFetch(path);

  usePolling(() => refetch({ silent: true }), 15000, true);

  const list = data?.results || [];

  return (
    <div className="container-pp page-enter">
      <div className="d-flex flex-column flex-sm-row align-items-sm-end justify-content-between gap-3 mb-4">
        <div>
          <h1 className="page-title">Incidents</h1>
          <p className="page-subtitle mb-0">
            Downtime events opened after 3 consecutive failed checks.
          </p>
        </div>

        <SegmentedTabs
          options={FILTER_OPTIONS}
          value={filter}
          onChange={setFilter}
          ariaLabel="Filter incidents"
        />
      </div>

      <div className="pp-card overflow-hidden">
        {error ? (
          <div className="p-4 text-center" style={{ color: "var(--danger)" }}>
            {error}
          </div>
        ) : loading ? (
          <div className="p-4 d-flex flex-column gap-3">
            {Array.from({ length: 4 }).map((_, i) => (
              <SkeletonLine key={i} height={54} />
            ))}
          </div>
        ) : list.length === 0 ? (
          <EmptyState
            icon={CheckCircleIcon}
            title={filter === "open" ? "No open incidents" : "No incidents yet"}
            description="All monitored endpoints are operating normally."
          />
        ) : (
          list.map((inc) => (
            <IncidentItem
              key={inc.id}
              incident={inc}
              onOpenMonitor={(id) => navigate(`/monitors/${id}`)}
            />
          ))
        )}
      </div>
    </div>
  );
}
