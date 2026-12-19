"""Orchestrates executing a monitor check and running Phase 2 intelligence.

Pipeline:
1. Perform HTTP/HTTPS check (+ content keyword check) via urllib.
2. Check if monitor is inside an active maintenance window.
3. Run 7-day z-score anomaly detection for successful checks.
4. Persist document to MongoDB `ping_logs`.
5. Run incident state machine (3 consecutive failures → open; 1st success → resolve).
6. Refresh risk score (linear trend slope + 1h vs 24h failure rate).
7. Refresh SSL expiry for HTTPS monitors and warn when < SSL_WARN_DAYS.
8. Dispatch alerts (email, Telegram, Discord) unless suppressed by maintenance.
"""

import logging

from django.conf import settings

from .alerts import dispatch_alerts
from .anomaly import detect_anomaly_for_monitor, evaluate_monitor_risk
from .checker import is_in_maintenance, perform_check
from .incidents import apply_check_to_monitor, format_duration
from .mongo import MongoUnavailableError, record_ping_log
from .ssl_check import check_ssl_expiry, days_until_expiry

logger = logging.getLogger(__name__)


def execute_monitor_check(monitor, defer_log=False):
    """Run one complete check cycle for a monitor.

    When `defer_log=True` (used by `run_scheduler`), returns the Mongo `log_doc`
    so the scheduler can batch-insert all tick logs in a single MongoDB write.
    """
    result = perform_check(monitor)
    in_maint = is_in_maintenance(monitor, now=result.checked_at)

    # Anomaly detection (uses 7-day baseline from MongoDB; >= 30 samples required)
    is_anomaly = False
    z_score = 0.0
    if result.is_up and not in_maint:
        is_anomaly, z_score = detect_anomaly_for_monitor(monitor.id, result.response_time_ms)

    log_doc = {
        "monitor_id": monitor.id,
        "user_id": monitor.user_id,
        "checked_at": result.checked_at,
        "status_code": result.status_code,
        "response_time_ms": result.response_time_ms,
        "is_up": result.is_up,
        "content_ok": result.content_ok,
        "is_anomaly": is_anomaly,
        "in_maintenance": in_maint,
        "error": result.error,
    }

    if not defer_log:
        try:
            record_ping_log(log_doc)
        except MongoUnavailableError:
            logger.warning(
                "MongoDB unavailable while saving ping log for monitor %s", monitor.id
            )

    transition = apply_check_to_monitor(monitor, result, in_maintenance=in_maint)

    # Re-evaluate risk level from latest 1h / 24h window
    evaluate_monitor_risk(monitor)

    # SSL expiry check for HTTPS endpoints
    ssl_warn_days = getattr(settings, "SSL_WARN_DAYS", 14)
    prev_ssl_days = days_until_expiry(monitor.ssl_expires_at, now=result.checked_at)
    if monitor.url.lower().startswith("https://"):
        expires_at = check_ssl_expiry(monitor.url, timeout=5)
        if expires_at is not None and expires_at != monitor.ssl_expires_at:
            monitor.ssl_expires_at = expires_at
            monitor.save(update_fields=["ssl_expires_at"])

    # Alert dispatching (suppressed during maintenance windows)
    if not in_maint:
        if transition.event == "opened" and transition.incident:
            reason = transition.incident.failure_reason
            subject = f"[PingPulse DOWN] {monitor.name}"
            msg = (
                f"[DOWN] {monitor.name} ({monitor.url}) failed 3 consecutive checks.\n"
                f"Reason: {reason}"
            )
            dispatch_alerts(monitor, "down", subject, msg)

        elif transition.event == "resolved" and transition.incident:
            dur = format_duration(transition.incident.duration_seconds)
            subject = f"[PingPulse RECOVERED] {monitor.name}"
            msg = (
                f"[RECOVERED] {monitor.name} ({monitor.url}) is back UP after {dur}.\n"
                f"Latest check: HTTP {result.status_code} in {result.response_time_ms:.0f}ms."
            )
            dispatch_alerts(monitor, "recovered", subject, msg)

        if is_anomaly:
            subject = f"[PingPulse ANOMALY] Slow response on {monitor.name}"
            msg = (
                f"[ANOMALY] {monitor.name} responded in {result.response_time_ms:.0f}ms "
                f"(z-score {z_score:.2f} vs. 7-day baseline)."
            )
            dispatch_alerts(monitor, "anomaly", subject, msg)

        cur_ssl_days = days_until_expiry(monitor.ssl_expires_at, now=result.checked_at)
        # Only alert when crossing into warning threshold (or first time noticed)
        if (
            cur_ssl_days is not None
            and cur_ssl_days < ssl_warn_days
            and (prev_ssl_days is None or prev_ssl_days >= ssl_warn_days)
        ):
            subject = f"[PingPulse SSL] Certificate expiring soon for {monitor.name}"
            msg = (
                f"[SSL] {monitor.name} ({monitor.url}) TLS certificate expires in "
                f"{cur_ssl_days} day(s)."
            )
            dispatch_alerts(monitor, "ssl", subject, msg)

    return {
        "result": result,
        "log_doc": log_doc,
        "in_maintenance": in_maint,
        "is_anomaly": is_anomaly,
        "z_score": z_score,
        "transition": transition,
    }
