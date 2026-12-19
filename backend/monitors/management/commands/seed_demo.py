"""Seed realistic demo data for PingPulse so the dashboard feels alive immediately.

Creates:
- Demo user: demo / demo12345
- 6 monitors (healthy, slow/warning, one down with an open incident)
- Past resolved incidents + 1 open incident
- Alert channels (email enabled, discord disabled)
- 1 upcoming maintenance window
- 7 days of MongoDB ping history with a latency spike and a past outage
"""

import random
from datetime import datetime, timedelta, timezone

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from monitors.models import AlertChannel, Incident, MaintenanceWindow, Monitor
from monitors.mongo import MongoUnavailableError, get_alert_logs, get_ping_logs

User = get_user_model()


class Command(BaseCommand):
    help = "Seed demo user, 6 monitors, incidents, and 7 days of MongoDB ping logs."

    def handle(self, *args, **options):
        random.seed(42)

        user, created = User.objects.get_or_create(
            username="demo",
            defaults={"email": "demo@pingpulse.local"},
        )
        if created:
            user.set_password("demo12345")
            user.save()
            self.stdout.write(self.style.SUCCESS("Created demo user (demo / demo12345)."))
        else:
            user.set_password("demo12345")
            user.save()
            self.stdout.write("Demo user already exists (password reset to demo12345).")

        now = datetime.now(timezone.utc)

        monitor_specs = [
            {
                "name": "Core REST API",
                "url": "https://api.example.com/health",
                "method": "GET",
                "expected_status": 200,
                "interval_minutes": 1,
                "timeout_seconds": 10,
                "keyword": "ok",
                "current_status": Monitor.STATUS_UP,
                "consecutive_failures": 0,
                "risk_level": Monitor.RISK_HEALTHY,
                "base_ms": 88,
                "jitter": 18,
                "ssl_days": 62,
                "profile": "healthy",
            },
            {
                "name": "Web App Edge",
                "url": "https://app.example.com",
                "method": "GET",
                "expected_status": 200,
                "interval_minutes": 1,
                "timeout_seconds": 10,
                "keyword": "",
                "current_status": Monitor.STATUS_UP,
                "consecutive_failures": 0,
                "risk_level": Monitor.RISK_HEALTHY,
                "base_ms": 124,
                "jitter": 26,
                "ssl_days": 45,
                "profile": "spike",
            },
            {
                "name": "Auth Token Service",
                "url": "https://auth.example.com/v1/status",
                "method": "GET",
                "expected_status": 200,
                "interval_minutes": 2,
                "timeout_seconds": 10,
                "keyword": "healthy",
                "current_status": Monitor.STATUS_UP,
                "consecutive_failures": 0,
                "risk_level": Monitor.RISK_WARNING,
                "base_ms": 215,
                "jitter": 48,
                "ssl_days": 9,  # Triggers SSL expiring soon warning (< 14 days)
                "profile": "degrading",
            },
            {
                "name": "Analytics Ingest",
                "url": "https://ingest.example.com/ping",
                "method": "POST",
                "expected_status": 200,
                "interval_minutes": 5,
                "timeout_seconds": 15,
                "keyword": "",
                "current_status": Monitor.STATUS_UP,
                "consecutive_failures": 0,
                "risk_level": Monitor.RISK_AT_RISK,
                "base_ms": 480,
                "jitter": 110,
                "ssl_days": 84,
                "profile": "slow",
            },
            {
                "name": "Payments Webhook",
                "url": "https://payments.example.com/webhooks/health",
                "method": "GET",
                "expected_status": 200,
                "interval_minutes": 1,
                "timeout_seconds": 10,
                "keyword": "ready",
                "current_status": Monitor.STATUS_DOWN,
                "consecutive_failures": 6,
                "risk_level": Monitor.RISK_AT_RISK,
                "base_ms": 152,
                "jitter": 32,
                "ssl_days": 28,
                "profile": "down",
            },
            {
                "name": "Docs CDN",
                "url": "https://docs.example.com",
                "method": "HEAD",
                "expected_status": 200,
                "interval_minutes": 10,
                "timeout_seconds": 10,
                "keyword": "",
                "current_status": Monitor.STATUS_UP,
                "consecutive_failures": 0,
                "risk_level": Monitor.RISK_HEALTHY,
                "base_ms": 46,
                "jitter": 12,
                "ssl_days": 118,
                "profile": "healthy",
            },
        ]

        created_monitors = {}
        for spec in monitor_specs:
            ssl_exp = now + timedelta(days=spec["ssl_days"]) if spec["url"].startswith("https://") else None
            mon, _ = Monitor.objects.update_or_create(
                user=user,
                name=spec["name"],
                defaults={
                    "url": spec["url"],
                    "method": spec["method"],
                    "expected_status": spec["expected_status"],
                    "interval_minutes": spec["interval_minutes"],
                    "timeout_seconds": spec["timeout_seconds"],
                    "keyword": spec["keyword"],
                    "is_active": True,
                    "current_status": spec["current_status"],
                    "consecutive_failures": spec["consecutive_failures"],
                    "last_checked": now - timedelta(seconds=35),
                    "last_response_ms": float(spec["base_ms"] + (240 if spec["profile"] == "slow" else 0)),
                    "risk_level": spec["risk_level"],
                    "ssl_expires_at": ssl_exp,
                },
            )
            created_monitors[spec["name"]] = (mon, spec)

        # Reset demo incidents cleanly so repeated seed_demo calls stay idempotent
        Incident.objects.filter(monitor__user=user).delete()

        pay_mon = created_monitors["Payments Webhook"][0]
        Incident.objects.create(
            monitor=pay_mon,
            started_at=now - timedelta(minutes=38),
            status=Incident.STATUS_OPEN,
            failure_reason="Request timed out",
            summary="Opened after 3 consecutive failed checks. Upstream gateway stopped responding.",
        )

        edge_mon = created_monitors["Web App Edge"][0]
        Incident.objects.create(
            monitor=edge_mon,
            started_at=now - timedelta(days=2, hours=5),
            resolved_at=now - timedelta(days=2, hours=4, minutes=41),
            status=Incident.STATUS_RESOLVED,
            failure_reason="Expected HTTP 200, got 502",
            summary="Recovered after 19m 0s. Latest check returned HTTP 200 in 128ms.",
        )

        auth_mon = created_monitors["Auth Token Service"][0]
        Incident.objects.create(
            monitor=auth_mon,
            started_at=now - timedelta(days=4, hours=11),
            resolved_at=now - timedelta(days=4, hours=10, minutes=52),
            status=Incident.STATUS_RESOLVED,
            failure_reason="Connection refused",
            summary="Recovered after 8m 0s. Latest check returned HTTP 200 in 194ms.",
        )

        # Alert channels
        AlertChannel.objects.get_or_create(
            user=user,
            type=AlertChannel.TYPE_EMAIL,
            target="demo@pingpulse.local",
            defaults={"enabled": True},
        )
        AlertChannel.objects.get_or_create(
            user=user,
            type=AlertChannel.TYPE_DISCORD,
            target="https://discord.com/api/webhooks/000000/demo-placeholder",
            defaults={"enabled": False},
        )

        # Upcoming maintenance window
        docs_mon = created_monitors["Docs CDN"][0]
        if not MaintenanceWindow.objects.filter(monitor=docs_mon).exists():
            MaintenanceWindow.objects.create(
                monitor=docs_mon,
                starts_at=now + timedelta(hours=18),
                ends_at=now + timedelta(hours=19),
                note="Scheduled CDN certificate rotation",
            )

        # Seed MongoDB time-series history (7 days, every 15 min = 672 points/monitor)
        try:
            ping_col = get_ping_logs()
            alert_col = get_alert_logs()
        except MongoUnavailableError as exc:
            self.stdout.write(
                self.style.WARNING(
                    f"SQLite demo data seeded, but MongoDB was unreachable: {exc}\n"
                    "Start mongod and re-run `python manage.py seed_demo` to populate ping logs."
                )
            )
            return

        ping_col.delete_many({"user_id": user.id})
        alert_col.delete_many({"user_id": user.id})

        step = timedelta(minutes=15)
        start = now - timedelta(days=7)
        total_steps = int((now - start) / step)

        docs = []
        for name, (mon, spec) in created_monitors.items():
            base = spec["base_ms"]
            jitter = spec["jitter"]
            profile = spec["profile"]

            for i in range(total_steps + 1):
                ts = start + (i * step)
                age_hours = (now - ts).total_seconds() / 3600.0
                ms = max(18.0, random.gauss(base, jitter))
                is_up = True
                code = spec["expected_status"]
                error = ""
                is_anomaly = False

                if profile == "spike":
                    # Noticeable latency spike ~6 hours ago
                    if 5.5 <= age_hours <= 6.2:
                        ms = base * 4.4 + random.uniform(40, 110)
                        is_anomaly = True
                    # Past outage 2d 5h ago
                    if 52.68 <= age_hours <= 53.0:
                        is_up = False
                        code = 502
                        error = "Expected HTTP 200, got 502"

                elif profile == "degrading":
                    # Gradual rise over the last hour
                    if age_hours <= 1.2:
                        ms += (1.2 - age_hours) * 185
                    if 106.86 <= age_hours <= 107.0:
                        is_up = False
                        code = None
                        ms = 0.0
                        error = "Connection refused"

                elif profile == "slow":
                    # Elevated latency + intermittent anomaly spikes
                    if age_hours <= 1.0:
                        ms += (1.0 - age_hours) * 360
                    if random.random() < 0.018:
                        ms = base * 3.1
                        is_anomaly = True
                    if random.random() < 0.012:
                        is_up = False
                        code = 504
                        error = "Expected HTTP 200, got 504"

                elif profile == "down":
                    # Open outage for the last 38 minutes
                    if age_hours <= 0.65:
                        is_up = False
                        code = None
                        ms = float(spec["timeout_seconds"] * 1000)
                        error = "Request timed out"

                docs.append(
                    {
                        "monitor_id": mon.id,
                        "user_id": user.id,
                        "checked_at": ts,
                        "status_code": code,
                        "response_time_ms": round(ms, 1),
                        "is_up": is_up,
                        "content_ok": is_up,
                        "is_anomaly": is_anomaly,
                        "in_maintenance": False,
                        "error": error,
                    }
                )

        if docs:
            ping_col.insert_many(docs)

        alert_col.insert_many(
            [
                {
                    "user_id": user.id,
                    "monitor_id": pay_mon.id,
                    "channel": "email",
                    "kind": "down",
                    "sent_at": now - timedelta(minutes=38),
                    "success": True,
                    "message": "[DOWN] Payments Webhook failed 3 consecutive checks: Request timed out",
                },
                {
                    "user_id": user.id,
                    "monitor_id": auth_mon.id,
                    "channel": "email",
                    "kind": "ssl",
                    "sent_at": now - timedelta(hours=12),
                    "success": True,
                    "message": "[SSL] Auth Token Service certificate expires in 9 days.",
                },
                {
                    "user_id": user.id,
                    "monitor_id": edge_mon.id,
                    "channel": "email",
                    "kind": "anomaly",
                    "sent_at": now - timedelta(hours=6),
                    "success": True,
                    "message": "[ANOMALY] Web App Edge latency spiked to 562ms (z-score > 3).",
                },
                {
                    "user_id": user.id,
                    "monitor_id": edge_mon.id,
                    "channel": "email",
                    "kind": "recovered",
                    "sent_at": now - timedelta(days=2, hours=4, minutes=41),
                    "success": True,
                    "message": "[RECOVERED] Web App Edge is back UP after 19m 0s.",
                },
            ]
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(created_monitors)} monitors, 3 incidents, and {len(docs)} ping logs."
            )
        )
