"""Cross-platform background scheduler command for PingPulse.

Supports Linux (systemd SIGTERM / SIGINT) and Windows (Ctrl+C / SIGINT / SIGBREAK).
Batches MongoDB `ping_logs` writes per tick to stay well within MongoDB Atlas free
tier limits (0.5 GB storage, 100 ops/sec). All output is flushed to stdout for
journald (Linux) and redirected log files (Windows).

Usage:
    python manage.py run_scheduler
    python manage.py run_scheduler --once
    python manage.py run_scheduler --interval 15
"""

import signal
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.utils import timezone

from monitors.models import Monitor
from monitors.mongo import (
    MongoUnavailableError,
    batch_record_ping_logs,
    ensure_startup_indexes,
)
from monitors.pipeline import execute_monitor_check


def _configure_utf8_console():
    """Avoid UnicodeEncodeError on Windows cp1252 consoles."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _run_single_check(monitor_id):
    """Worker executed inside ThreadPoolExecutor. Never raises unhandled errors."""
    close_old_connections()
    try:
        monitor = Monitor.objects.select_related("user").get(pk=monitor_id, is_active=True)
        outcome = execute_monitor_check(monitor, defer_log=True)
        res = outcome["result"]
        transition = outcome["transition"]
        return {
            "name": monitor.name,
            "is_up": res.is_up,
            "code": res.status_code,
            "ms": res.response_time_ms,
            "event": transition.event,
            "error": res.error,
            "log_doc": outcome["log_doc"],
        }
    except Monitor.DoesNotExist:
        return None
    except Exception as exc:  # pragma: no cover - defensive worker guard
        return {
            "name": f"monitor#{monitor_id}",
            "is_up": False,
            "code": None,
            "ms": 0.0,
            "event": None,
            "error": str(exc)[:240],
            "log_doc": None,
        }
    finally:
        close_old_connections()


class Command(BaseCommand):
    help = "Run the PingPulse background monitor scheduler (Linux & Windows safe)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--once",
            action="store_true",
            help="Run a single scheduler tick and exit.",
        )
        parser.add_argument(
            "--interval",
            type=int,
            default=getattr(settings, "SCHEDULER_TICK_SECONDS", 15),
            help="Seconds between scheduler ticks (default: 15).",
        )
        parser.add_argument(
            "--workers",
            type=int,
            default=getattr(settings, "SCHEDULER_MAX_WORKERS", 8),
            help="Maximum concurrent check threads (default: 8).",
        )

    def _log(self, msg, style=None):
        text = style(msg) if style else msg
        self.stdout.write(text)
        try:
            self.stdout.flush()
        except Exception:
            pass

    def handle(self, *args, **options):
        _configure_utf8_console()
        run_once = options["once"]
        tick_seconds = max(1, options["interval"])
        max_workers = max(1, options["workers"])
        stop_event = threading.Event()

        def _handle_stop(signum, frame):
            sig_name = getattr(signal.Signals(signum), "name", str(signum))
            self._log(f"\nReceived {sig_name} — stopping scheduler gracefully...", self.style.WARNING)
            stop_event.set()

        signal.signal(signal.SIGINT, _handle_stop)
        if hasattr(signal, "SIGTERM"):
            signal.signal(signal.SIGTERM, _handle_stop)
        if hasattr(signal, "SIGBREAK"):  # Windows Ctrl+Break / console stop signal
            signal.signal(signal.SIGBREAK, _handle_stop)

        # Idempotent MongoDB index verification at startup
        mongo_ok, mongo_msg = ensure_startup_indexes()
        if mongo_ok:
            self._log(mongo_msg, self.style.SUCCESS)
        else:
            self._log(f"WARNING: {mongo_msg} Checks will continue and retry.", self.style.WARNING)

        self._log(
            f"PingPulse scheduler started (tick={tick_seconds}s, workers={max_workers})",
            self.style.SUCCESS,
        )

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            while not stop_event.is_set():
                now = timezone.now()
                try:
                    due_ids = [
                        m.id
                        for m in Monitor.objects.filter(is_active=True)
                        if m.is_due(now=now)
                    ]
                except Exception as exc:
                    self._log(f"[{now:%H:%M:%S}] DB error fetching due monitors: {exc}", self.style.ERROR)
                    due_ids = []

                if due_ids:
                    self._log(f"[{now:%H:%M:%S}] Running {len(due_ids)} due check(s)...")
                    futures = {executor.submit(_run_single_check, mid): mid for mid in due_ids}
                    log_batch = []

                    for fut in as_completed(futures):
                        info = fut.result()
                        if not info:
                            continue
                        if info["log_doc"] is not None:
                            log_batch.append(info["log_doc"])
                        tag = "UP" if info["is_up"] else "FAIL"
                        event_note = f" [{info['event'].upper()}]" if info["event"] else ""
                        detail = f" ({info['error']})" if info["error"] else ""
                        line = (
                            f"  {info['name']}: {tag} code={info['code']} "
                            f"{info['ms']:.0f}ms{event_note}{detail}"
                        )
                        self._log(line, self.style.SUCCESS if info["is_up"] else self.style.ERROR)

                    # Single batched MongoDB insert per tick (Atlas free-tier efficient)
                    if log_batch:
                        try:
                            batch_record_ping_logs(log_batch)
                        except MongoUnavailableError as exc:
                            self._log(
                                f"  WARNING: Dropped {len(log_batch)} ping log(s) — {exc}",
                                self.style.WARNING,
                            )

                if run_once:
                    break
                stop_event.wait(tick_seconds)

        self._log("PingPulse scheduler stopped.")
