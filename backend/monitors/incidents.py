"""Incident state machine for PingPulse.

Rules:
- Single or double failures never open an incident.
- 3 consecutive failures open an Incident and transition monitor status to DOWN.
- The first successful check resolves any open incident, computes duration, and
  returns an event descriptor so the caller can dispatch recovery alerts.
"""

from dataclasses import dataclass

from django.utils import timezone

from .models import Incident, Monitor

FAILURE_THRESHOLD = 3


@dataclass
class IncidentTransition:
    """Describes any state transition triggered by processing a check."""

    event: str | None = None  # "opened", "resolved", or None
    incident: Incident | None = None
    previous_status: str = ""
    new_status: str = ""


def format_duration(seconds):
    """Format seconds into a concise human-readable duration."""
    seconds = max(0, int(seconds))
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if secs or not parts:
        parts.append(f"{secs}s")
    return " ".join(parts)


def apply_check_to_monitor(monitor, result, in_maintenance=False, failure_threshold=FAILURE_THRESHOLD):
    """Update Monitor state & Incident records from a CheckResult.

    Returns an IncidentTransition indicating whether an incident opened or resolved.
    During a maintenance window, checks still update last_checked / response time
    but do not open new incidents or change failure counters.
    """
    previous_status = monitor.current_status
    monitor.last_checked = result.checked_at
    monitor.last_response_ms = result.response_time_ms

    if in_maintenance:
        monitor.save(update_fields=["last_checked", "last_response_ms"])
        return IncidentTransition(
            event=None,
            incident=None,
            previous_status=previous_status,
            new_status=monitor.current_status,
        )

    if result.is_up:
        monitor.consecutive_failures = 0
        monitor.current_status = Monitor.STATUS_UP
        open_incident = (
            Incident.objects.filter(monitor=monitor, status=Incident.STATUS_OPEN)
            .order_by("-started_at")
            .first()
        )
        monitor.save(
            update_fields=[
                "last_checked",
                "last_response_ms",
                "consecutive_failures",
                "current_status",
            ]
        )
        if open_incident:
            now = result.checked_at or timezone.now()
            open_incident.status = Incident.STATUS_RESOLVED
            open_incident.resolved_at = now
            dur = format_duration((now - open_incident.started_at).total_seconds())
            open_incident.summary = (
                f"Recovered after {dur}. Latest check returned HTTP "
                f"{result.status_code} in {result.response_time_ms:.0f}ms."
            )
            open_incident.save(update_fields=["status", "resolved_at", "summary"])
            return IncidentTransition(
                event="resolved",
                incident=open_incident,
                previous_status=previous_status,
                new_status=monitor.current_status,
            )
        return IncidentTransition(
            event=None,
            incident=None,
            previous_status=previous_status,
            new_status=monitor.current_status,
        )

    # Failed check
    monitor.consecutive_failures += 1
    reason = result.error or f"HTTP {result.status_code or 'error'}"
    transition = IncidentTransition(
        event=None,
        incident=None,
        previous_status=previous_status,
        new_status=monitor.current_status,
    )

    if monitor.consecutive_failures >= failure_threshold:
        monitor.current_status = Monitor.STATUS_DOWN
        existing_open = Incident.objects.filter(
            monitor=monitor, status=Incident.STATUS_OPEN
        ).first()
        if not existing_open:
            incident = Incident.objects.create(
                monitor=monitor,
                started_at=result.checked_at or timezone.now(),
                status=Incident.STATUS_OPEN,
                failure_reason=reason[:500],
                summary=(
                    f"Opened after {monitor.consecutive_failures} consecutive failed checks. "
                    f"Reason: {reason}"
                ),
            )
            transition = IncidentTransition(
                event="opened",
                incident=incident,
                previous_status=previous_status,
                new_status=Monitor.STATUS_DOWN,
            )
        else:
            # Update latest reason only if empty
            if not existing_open.failure_reason and reason:
                existing_open.failure_reason = reason[:500]
                existing_open.save(update_fields=["failure_reason"])
            transition.new_status = Monitor.STATUS_DOWN
    else:
        # Keep prior status until threshold is crossed (do not flap to DOWN on 1 failure)
        if previous_status == Monitor.STATUS_UNKNOWN:
            monitor.current_status = Monitor.STATUS_UP
        transition.new_status = monitor.current_status

    monitor.save(
        update_fields=[
            "last_checked",
            "last_response_ms",
            "consecutive_failures",
            "current_status",
        ]
    )
    return transition
