"""Smart anomaly detection and risk scoring using Python's statistics module.

- Z-score anomaly detection compares a check's latency against the monitor's
  last 7 days of healthy response times (requires >= 30 samples; flags z > 3).
- Risk level (HEALTHY / WARNING / AT_RISK) combines the 1-hour latency trend
  slope (ordinary least squares) with 1h vs. 24h failure rates.
"""

import statistics
from datetime import datetime, timedelta, timezone

from .models import Monitor
from .mongo import MongoUnavailableError, get_ping_logs

Z_SCORE_THRESHOLD = 3.0
MIN_SAMPLES = 30
BASELINE_DAYS = 7


def compute_z_score_anomaly(
    latency_ms, samples, threshold=Z_SCORE_THRESHOLD, min_samples=MIN_SAMPLES
):
    """Return (is_anomaly, z_score) for latency_ms relative to baseline samples."""
    clean = [float(x) for x in samples if x is not None and x > 0]
    if latency_ms is None or latency_ms <= 0 or len(clean) < min_samples:
        return False, 0.0

    avg = statistics.mean(clean)
    sd = statistics.stdev(clean)
    if sd <= 0.0:
        return False, 0.0

    z = (float(latency_ms) - avg) / sd
    return z > threshold, round(z, 2)


def compute_linear_slope(values):
    """Simple ordinary least squares slope (ms per sample index)."""
    n = len(values)
    if n < 3:
        return 0.0
    xs = list(range(n))
    mean_x = (n - 1) / 2.0
    mean_y = statistics.mean(values)
    num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, values))
    den = sum((x - mean_x) ** 2 for x in xs)
    if den == 0:
        return 0.0
    return num / den


def compute_risk_level(recent_1h_latencies, fail_rate_1h, fail_rate_24h, is_currently_down=False):
    """Classify monitor health risk from latency slope and failure-rate acceleration."""
    if is_currently_down:
        return Monitor.RISK_AT_RISK

    slope = compute_linear_slope([float(x) for x in recent_1h_latencies if x and x > 0])
    score = 0

    # Failure rate spike (1h vs 24h baseline)
    if fail_rate_1h >= 0.2:
        score += 3
    elif fail_rate_1h >= 0.08 or (fail_rate_1h > fail_rate_24h * 2.5 and fail_rate_1h >= 0.03):
        score += 2
    elif fail_rate_1h > 0:
        score += 1

    # Rising latency trend slope (ms per check over last hour)
    if slope >= 15.0:
        score += 2
    elif slope >= 5.0:
        score += 1

    # Elevated baseline failure rate
    if fail_rate_24h >= 0.1:
        score += 1

    if score >= 3:
        return Monitor.RISK_AT_RISK
    if score >= 1:
        return Monitor.RISK_WARNING
    return Monitor.RISK_HEALTHY


def detect_anomaly_for_monitor(monitor_id, latency_ms, collection=None):
    """Fetch 7-day baseline stats via MongoDB aggregation and evaluate z-score."""
    if latency_ms is None or latency_ms <= 0:
        return False, 0.0

    try:
        col = collection if collection is not None else get_ping_logs()
        since = datetime.now(timezone.utc) - timedelta(days=BASELINE_DAYS)
        pipeline = [
            {
                "$match": {
                    "monitor_id": monitor_id,
                    "checked_at": {"$gte": since},
                    "is_up": True,
                    "response_time_ms": {"$gt": 0},
                }
            },
            {
                "$group": {
                    "_id": None,
                    "count": {"$sum": 1},
                    "mean": {"$avg": "$response_time_ms"},
                    "std": {"$stdDevSamp": "$response_time_ms"},
                }
            },
        ]
        docs = list(col.aggregate(pipeline))
    except MongoUnavailableError:
        return False, 0.0

    if not docs:
        return False, 0.0

    row = docs[0]
    count = row.get("count", 0)
    mean = row.get("mean")
    std = row.get("std")
    if count < MIN_SAMPLES or not std or std <= 0:
        return False, 0.0

    z = (float(latency_ms) - float(mean)) / float(std)
    return z > Z_SCORE_THRESHOLD, round(z, 2)


def evaluate_monitor_risk(monitor, collection=None):
    """Recompute and persist Monitor.risk_level using last 1h & 24h Mongo logs."""
    try:
        col = collection if collection is not None else get_ping_logs()
        now = datetime.now(timezone.utc)
        since_1h = now - timedelta(hours=1)
        since_24h = now - timedelta(hours=24)

        pipeline = [
            {"$match": {"monitor_id": monitor.id, "checked_at": {"$gte": since_24h}}},
            {"$sort": {"checked_at": 1}},
            {
                "$group": {
                    "_id": None,
                    "total_24h": {"$sum": 1},
                    "fail_24h": {"$sum": {"$cond": [{"$eq": ["$is_up", False]}, 1, 0]}},
                    "total_1h": {
                        "$sum": {"$cond": [{"$gte": ["$checked_at", since_1h]}, 1, 0]}
                    },
                    "fail_1h": {
                        "$sum": {
                            "$cond": [
                                {
                                    "$and": [
                                        {"$gte": ["$checked_at", since_1h]},
                                        {"$eq": ["$is_up", False]},
                                    ]
                                },
                                1,
                                0,
                            ]
                        }
                    },
                    "lat_1h": {
                        "$push": {
                            "$cond": [
                                {
                                    "$and": [
                                        {"$gte": ["$checked_at", since_1h]},
                                        {"$gt": ["$response_time_ms", 0]},
                                    ]
                                },
                                "$response_time_ms",
                                "$$REMOVE",
                            ]
                        }
                    },
                }
            },
        ]
        docs = list(col.aggregate(pipeline))
    except MongoUnavailableError:
        return monitor.risk_level

    if not docs:
        return monitor.risk_level

    row = docs[0]
    fail_rate_1h = (row["fail_1h"] / row["total_1h"]) if row["total_1h"] else 0.0
    fail_rate_24h = (row["fail_24h"] / row["total_24h"]) if row["total_24h"] else 0.0

    new_risk = compute_risk_level(
        row.get("lat_1h", []),
        fail_rate_1h,
        fail_rate_24h,
        is_currently_down=(monitor.current_status == Monitor.STATUS_DOWN),
    )
    if new_risk != monitor.risk_level:
        monitor.risk_level = new_risk
        monitor.save(update_fields=["risk_level"])
    return new_risk
