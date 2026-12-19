export function SkeletonLine({ width = "100%", height = 14, className = "" }) {
  return (
    <div
      className={`skeleton-shimmer ${className}`}
      style={{ width, height }}
      aria-hidden="true"
    />
  );
}

export function StatCardSkeleton() {
  return (
    <div className="stat-card">
      <SkeletonLine width="55%" height={12} />
      <SkeletonLine width="42%" height={30} className="mt-3" />
      <SkeletonLine width="70%" height={11} className="mt-2" />
    </div>
  );
}

export function MonitorRowSkeleton() {
  return (
    <div className="monitor-row" style={{ cursor: "default" }}>
      <div>
        <SkeletonLine width="48%" height={14} />
        <SkeletonLine width="74%" height={11} className="mt-2" />
      </div>
      <div className="monitor-col-spark">
        <SkeletonLine width="100%" height={26} />
      </div>
      <div>
        <SkeletonLine width="64%" height={14} />
      </div>
      <div className="monitor-col-latency">
        <SkeletonLine width="58%" height={14} />
      </div>
      <div className="monitor-col-risk">
        <SkeletonLine width="72%" height={22} />
      </div>
      <div />
    </div>
  );
}
