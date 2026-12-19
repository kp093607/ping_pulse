"""Monthly SLA report calculation combining SQLite incidents & MongoDB checks."""

import calendar
from datetime import datetime, timezone

from .models import Incident, Monitor
from .mongo import MongoUnavailableError, get_ping_logs
from .stats import compute_uptime_percentage


def parse_month_bounds(month_str):
    """Parse 'YYYY-MM' into (start_utc, end_utc, label)."""
    now = datetime.now(timezone.utc)
    if not month_str:
        year, month = now.year, now.month
    else:
        try:
            year_s, month_s = month_str.split("-", 1)
            year, month = int(year_s), int(month_s)
            if not (2000 <= year <= 2100 and 1 <= month <= 12):
                raise ValueError
        except ValueError:
            raise ValueError("Month must be formatted as YYYY-MM.")

    last_day = calendar.monthrange(year, month)[1]
    start = datetime(year, month, 1, 0, 0, 0, tzinfo=timezone.utc)
    end = datetime(year, month, last_day, 23, 59, 59, tzinfo=timezone.utc)
    return start, end, f"{year:04d}-{month:02d}"


def build_sla_report(user, month_str=None):
    """Generate an SLA summary + per-monitor breakdown for the requested month."""
    start, end, label = parse_month_bounds(month_str)
    now = datetime.now(timezone.utc)
    effective_end = min(end, now) if start <= now else end

    monitors = list(Monitor.objects.filter(user=user))
    monitor_ids = [m.id for m in monitors]

    incidents = list(
        Incident.objects.filter(
            monitor__user=user,
            started_at__lte=end,
        )
        .filter(resolved_at__gte=start)
        .select_related("monitor")
        | Incident.objects.filter(
            monitor__user=user,
            started_at__lte=end,
            resolved_at__isnull=True,
        ).select_related("monitor")
    )
    # Deduplicate in case of overlapping query
    seen = set()
    unique_incidents = []
    for inc in incidents:
        if inc.id not in seen:
            seen.add(inc.id)
            unique_incidents.append(inc)

    downtime_by_mon = {mid: 0.0 for mid in monitor_ids}
    inc_count_by_mon = {mid: 0 for mid in monitor_ids}
    mttr_samples = []

    for inc in unique_incidents:
        inc_start = max(inc.started_at, start)
        inc_end = min(inc.resolved_at or effective_end, effective_end)
        dur = max(0.0, (inc_end - inc_start).total_seconds())
        downtime_by_mon[inc.monitor_id] = downtime_by_mon.get(inc.monitor_id, 0.0) + dur
        inc_count_by_mon[inc.monitor_id] = inc_count_by_mon.get(inc.monitor_id, 0) + 1
        if inc.resolved_at:
            mttr_samples.append(max(0.0, (inc.resolved_at - inc.started_at).total_seconds()))

    # MongoDB uptime check counts per monitor for the month
    mongo_by_mon = {}
    mongo_available = True
    if monitor_ids:
        try:
            col = get_ping_logs()
            pipeline = [
                {
                    "$match": {
                        "monitor_id": {"$in": monitor_ids},
                        "checked_at": {"$gte": start, "$lte": end},
                    }
                },
                {
                    "$group": {
                        "_id": "$monitor_id",
                        "counted": {
                            "$sum": {"$cond": [{"$eq": ["$in_maintenance", True]}, 0, 1]}
                        },
                        "up": {
                            "$sum": {
                                "$cond": [
                                    {
                                        "$and": [
                                            {"$ne": ["$in_maintenance", True]},
                                            {"$eq": ["$is_up", True]},
                                        ]
                                    },
                                    1,
                                    0,
                                ]
                            }
                        },
                        "avg_ms": {
                            "$avg": {
                                "$cond": [
                                    {"$gt": ["$response_time_ms", 0]},
                                    "$response_time_ms",
                                    None,
                                ]
                            }
                        },
                    }
                },
            ]
            mongo_by_mon = {r["_id"]: r for r in col.aggregate(pipeline)}
        except MongoUnavailableError:
            mongo_available = False

    total_counted = 0
    total_up = 0
    breakdown = []
    for m in monitors:
        mrow = mongo_by_mon.get(m.id)
        if mrow:
            counted = mrow["counted"]
            up = mrow["up"]
            uptime = compute_uptime_percentage(up, counted)
            avg_ms = round(mrow["avg_ms"], 1) if mrow.get("avg_ms") is not None else None
            total_counted += counted
            total_up += up
        else:
            uptime = None
            avg_ms = None
            counted = 0

        breakdown.append(
            {
                "monitor_id": m.id,
                "name": m.name,
                "url": m.url,
                "uptime_percent": uptime,
                "checks": counted,
                "avg_ms": avg_ms,
                "downtime_minutes": round(downtime_by_mon.get(m.id, 0.0) / 60.0, 1),
                "incidents": inc_count_by_mon.get(m.id, 0),
            }
        )

    total_downtime_min = round(sum(downtime_by_mon.values()) / 60.0, 1)
    overall_uptime = compute_uptime_percentage(total_up, total_counted)
    mttr_minutes = (
        round((sum(mttr_samples) / len(mttr_samples)) / 60.0, 1) if mttr_samples else 0.0
    )

    return {
        "month": label,
        "generated_at": now.isoformat(),
        "overall_uptime_percent": overall_uptime,
        "total_downtime_minutes": total_downtime_min,
        "incident_count": len(unique_incidents),
        "mttr_minutes": mttr_minutes,
        "total_checks": total_counted,
        "mongo_available": mongo_available,
        "monitors": breakdown,
    }
