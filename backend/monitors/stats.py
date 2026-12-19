"""MongoDB aggregation pipelines for uptime, latency percentiles, and charts.

All heavy calculations run inside MongoDB aggregation pipelines rather than
loading raw ping documents into Python memory.
"""

from datetime import datetime, timedelta, timezone

from pymongo import DESCENDING

from .mongo import get_ping_logs

RANGE_CONFIG = {
    "1h": {"delta": timedelta(hours=1), "bucket_seconds": 60},
    "24h": {"delta": timedelta(hours=24), "bucket_seconds": 15 * 60},
    "7d": {"delta": timedelta(days=7), "bucket_seconds": 2 * 60 * 60},
    "30d": {"delta": timedelta(days=30), "bucket_seconds": 6 * 60 * 60},
}


def compute_uptime_percentage(up_count, total_count):
    """Pure helper to compute uptime percentage rounded to 2 decimal places."""
    if not total_count or total_count <= 0:
        return None
    return round((up_count / total_count) * 100.0, 2)


def get_monitor_stats(monitor_id, days=30, collection=None):
    """Aggregate uptime %, avg/min/max/p95 latency, and anomaly count."""
    col = collection if collection is not None else get_ping_logs()
    since = datetime.now(timezone.utc) - timedelta(days=days)

    pipeline = [
        {
            "$match": {
                "monitor_id": monitor_id,
                "checked_at": {"$gte": since},
            }
        },
        {"$sort": {"response_time_ms": 1}},
        {
            "$group": {
                "_id": None,
                "total_checks": {"$sum": 1},
                "counted_checks": {
                    "$sum": {"$cond": [{"$eq": ["$in_maintenance", True]}, 0, 1]}
                },
                "up_checks": {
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
                "anomaly_count": {
                    "$sum": {"$cond": [{"$eq": ["$is_anomaly", True]}, 1, 0]}
                },
                "avg_ms": {
                    "$avg": {
                        "$cond": [{"$gt": ["$response_time_ms", 0]}, "$response_time_ms", None]
                    }
                },
                "min_ms": {
                    "$min": {
                        "$cond": [{"$gt": ["$response_time_ms", 0]}, "$response_time_ms", None]
                    }
                },
                "max_ms": {
                    "$max": {
                        "$cond": [{"$gt": ["$response_time_ms", 0]}, "$response_time_ms", None]
                    }
                },
                "latencies": {
                    "$push": {
                        "$cond": [{"$gt": ["$response_time_ms", 0]}, "$response_time_ms", "$$REMOVE"]
                    }
                },
            }
        },
        {
            "$project": {
                "_id": 0,
                "total_checks": 1,
                "counted_checks": 1,
                "up_checks": 1,
                "anomaly_count": 1,
                "avg_ms": 1,
                "min_ms": 1,
                "max_ms": 1,
                "lat_count": {"$size": "$latencies"},
                "p95_ms": {
                    "$cond": [
                        {"$gt": [{"$size": "$latencies"}, 0]},
                        {
                            "$arrayElemAt": [
                                "$latencies",
                                {
                                    "$min": [
                                        {
                                            "$subtract": [
                                                {"$size": "$latencies"},
                                                1,
                                            ]
                                        },
                                        {
                                            "$floor": {
                                                "$multiply": [
                                                    {"$size": "$latencies"},
                                                    0.95,
                                                ]
                                            }
                                        },
                                    ]
                                },
                            ]
                        },
                        None,
                    ]
                },
            }
        },
    ]

    docs = list(col.aggregate(pipeline))
    if not docs:
        return {
            "range_days": days,
            "total_checks": 0,
            "counted_checks": 0,
            "up_checks": 0,
            "uptime_percent": None,
            "avg_ms": None,
            "min_ms": None,
            "max_ms": None,
            "p95_ms": None,
            "anomaly_count": 0,
        }

    row = docs[0]
    uptime = compute_uptime_percentage(row["up_checks"], row["counted_checks"])
    return {
        "range_days": days,
        "total_checks": row["total_checks"],
        "counted_checks": row["counted_checks"],
        "up_checks": row["up_checks"],
        "uptime_percent": uptime,
        "avg_ms": round(row["avg_ms"], 1) if row.get("avg_ms") is not None else None,
        "min_ms": round(row["min_ms"], 1) if row.get("min_ms") is not None else None,
        "max_ms": round(row["max_ms"], 1) if row.get("max_ms") is not None else None,
        "p95_ms": round(row["p95_ms"], 1) if row.get("p95_ms") is not None else None,
        "anomaly_count": row.get("anomaly_count", 0),
    }


def get_bucketed_logs(monitor_id, range_key="24h", collection=None):
    """Return time-bucketed latency and uptime series for charts."""
    col = collection if collection is not None else get_ping_logs()
    cfg = RANGE_CONFIG.get(range_key, RANGE_CONFIG["24h"])
    since = datetime.now(timezone.utc) - cfg["delta"]
    bucket_ms = cfg["bucket_seconds"] * 1000

    pipeline = [
        {"$match": {"monitor_id": monitor_id, "checked_at": {"$gte": since}}},
        {
            "$group": {
                "_id": {
                    "$subtract": [
                        {"$toLong": "$checked_at"},
                        {"$mod": [{"$toLong": "$checked_at"}, bucket_ms]},
                    ]
                },
                "avg_ms": {"$avg": "$response_time_ms"},
                "max_ms": {"$max": "$response_time_ms"},
                "min_ms": {"$min": "$response_time_ms"},
                "total": {"$sum": 1},
                "up": {"$sum": {"$cond": [{"$eq": ["$is_up", True]}, 1, 0]}},
                "anomalies": {"$sum": {"$cond": [{"$eq": ["$is_anomaly", True]}, 1, 0]}},
            }
        },
        {"$sort": {"_id": 1}},
    ]

    points = []
    for row in col.aggregate(pipeline):
        ts = datetime.fromtimestamp(row["_id"] / 1000.0, tz=timezone.utc)
        points.append(
            {
                "timestamp": ts.isoformat(),
                "avg_ms": round(row["avg_ms"] or 0, 1),
                "max_ms": round(row["max_ms"] or 0, 1),
                "min_ms": round(row["min_ms"] or 0, 1),
                "total": row["total"],
                "up": row["up"],
                "uptime_percent": compute_uptime_percentage(row["up"], row["total"]),
                "has_anomaly": row["anomalies"] > 0,
                "anomaly_count": row["anomalies"],
            }
        )
    return points


def get_recent_checks(monitor_id, limit=90, collection=None):
    """Fetch the most recent N checks for the uptime strip and table."""
    col = collection if collection is not None else get_ping_logs()
    cursor = (
        col.find({"monitor_id": monitor_id}, {"_id": 0})
        .sort("checked_at", DESCENDING)
        .limit(limit)
    )
    items = []
    for doc in cursor:
        checked = doc.get("checked_at")
        items.append(
            {
                "checked_at": checked.isoformat() if isinstance(checked, datetime) else checked,
                "status_code": doc.get("status_code"),
                "response_time_ms": round(doc.get("response_time_ms") or 0, 1),
                "is_up": bool(doc.get("is_up")),
                "content_ok": bool(doc.get("content_ok", True)),
                "is_anomaly": bool(doc.get("is_anomaly", False)),
                "in_maintenance": bool(doc.get("in_maintenance", False)),
                "error": doc.get("error", ""),
            }
        )
    return items


def get_bulk_monitor_summaries(monitor_ids, days=30, sparkline_points=24, collection=None):
    """Aggregate 30-day uptime and recent sparkline points for a list of monitors."""
    if not monitor_ids:
        return {}
    col = collection if collection is not None else get_ping_logs()
    since = datetime.now(timezone.utc) - timedelta(days=days)

    uptime_pipeline = [
        {"$match": {"monitor_id": {"$in": monitor_ids}, "checked_at": {"$gte": since}}},
        {
            "$group": {
                "_id": "$monitor_id",
                "counted": {"$sum": {"$cond": [{"$eq": ["$in_maintenance", True]}, 0, 1]}},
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
                        "$cond": [{"$gt": ["$response_time_ms", 0]}, "$response_time_ms", None]
                    }
                },
                "anomalies_24h": {
                    "$sum": {
                        "$cond": [
                            {
                                "$and": [
                                    {"$eq": ["$is_anomaly", True]},
                                    {
                                        "$gte": [
                                            "$checked_at",
                                            datetime.now(timezone.utc) - timedelta(hours=24),
                                        ]
                                    },
                                ]
                            },
                            1,
                            0,
                        ]
                    }
                },
            }
        },
    ]

    result = {
        mid: {
            "uptime_percent": None,
            "avg_ms": None,
            "anomalies_24h": 0,
            "sparkline": [],
        }
        for mid in monitor_ids
    }
    for row in col.aggregate(uptime_pipeline):
        mid = row["_id"]
        result[mid]["uptime_percent"] = compute_uptime_percentage(row["up"], row["counted"])
        result[mid]["avg_ms"] = (
            round(row["avg_ms"], 1) if row.get("avg_ms") is not None else None
        )
        result[mid]["anomalies_24h"] = row.get("anomalies_24h", 0)

    # Fetch compact sparkline series (last N points per monitor via aggregation)
    spark_since = datetime.now(timezone.utc) - timedelta(hours=24)
    spark_pipeline = [
        {"$match": {"monitor_id": {"$in": monitor_ids}, "checked_at": {"$gte": spark_since}}},
        {"$sort": {"checked_at": -1}},
        {
            "$group": {
                "_id": "$monitor_id",
                "points": {
                    "$push": {
                        "ms": "$response_time_ms",
                        "up": "$is_up",
                        "anom": "$is_anomaly",
                    }
                },
            }
        },
        {"$project": {"points": {"$slice": ["$points", sparkline_points]}}},
    ]
    for row in col.aggregate(spark_pipeline):
        pts = list(reversed(row["points"]))
        result[row["_id"]]["sparkline"] = [
            {
                "ms": round(p.get("ms") or 0, 1),
                "up": bool(p.get("up")),
                "anom": bool(p.get("anom")),
            }
            for p in pts
        ]

    return result


def get_daily_uptime_bars(monitor_id, days=90, collection=None):
    """Aggregate per-day uptime status for the 90-day public status page bars."""
    col = collection if collection is not None else get_ping_logs()
    today = datetime.now(timezone.utc).date()
    since = datetime.combine(today - timedelta(days=days - 1), datetime.min.time(), tzinfo=timezone.utc)

    pipeline = [
        {"$match": {"monitor_id": monitor_id, "checked_at": {"$gte": since}}},
        {
            "$group": {
                "_id": {
                    "$dateToString": {"format": "%Y-%m-%d", "date": "$checked_at"}
                },
                "counted": {"$sum": {"$cond": [{"$eq": ["$in_maintenance", True]}, 0, 1]}},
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
                "total": {"$sum": 1},
            }
        },
    ]

    by_day = {row["_id"]: row for row in col.aggregate(pipeline)}
    bars = []
    for offset in range(days - 1, -1, -1):
        d = today - timedelta(days=offset)
        key = d.isoformat()
        row = by_day.get(key)
        if not row:
            bars.append({"date": key, "status": "no_data", "uptime_percent": None, "checks": 0})
            continue
        pct = compute_uptime_percentage(row["up"], row["counted"])
        if pct is None:
            status = "maintenance"
        elif pct >= 99.5:
            status = "up"
        elif pct >= 95.0:
            status = "degraded"
        else:
            status = "down"
        bars.append(
            {
                "date": key,
                "status": status,
                "uptime_percent": pct,
                "checks": row["total"],
            }
        )
    return bars


def get_dashboard_summary(user_id, monitor_ids, days=30, collection=None):
    """Aggregate overall uptime and average response time across a user's monitors."""
    if not monitor_ids:
        return {"uptime_percent": None, "avg_ms": None, "checks_30d": 0, "anomalies_24h": 0}
    col = collection if collection is not None else get_ping_logs()
    since = datetime.now(timezone.utc) - timedelta(days=days)
    since_24h = datetime.now(timezone.utc) - timedelta(hours=24)

    pipeline = [
        {
            "$match": {
                "user_id": user_id,
                "monitor_id": {"$in": monitor_ids},
                "checked_at": {"$gte": since},
            }
        },
        {
            "$group": {
                "_id": None,
                "total_checks": {"$sum": 1},
                "counted": {"$sum": {"$cond": [{"$eq": ["$in_maintenance", True]}, 0, 1]}},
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
                        "$cond": [{"$gt": ["$response_time_ms", 0]}, "$response_time_ms", None]
                    }
                },
                "anomalies_24h": {
                    "$sum": {
                        "$cond": [
                            {
                                "$and": [
                                    {"$eq": ["$is_anomaly", True]},
                                    {"$gte": ["$checked_at", since_24h]},
                                ]
                            },
                            1,
                            0,
                        ]
                    }
                },
            }
        },
    ]

    docs = list(col.aggregate(pipeline))
    if not docs:
        return {"uptime_percent": None, "avg_ms": None, "checks_30d": 0, "anomalies_24h": 0}
    row = docs[0]
    return {
        "uptime_percent": compute_uptime_percentage(row["up"], row["counted"]),
        "avg_ms": round(row["avg_ms"], 1) if row.get("avg_ms") is not None else None,
        "checks_30d": row["total_checks"],
        "anomalies_24h": row.get("anomalies_24h", 0),
    }
