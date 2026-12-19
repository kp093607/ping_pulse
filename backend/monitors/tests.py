"""Unit tests for PingPulse core logic: incident state machine, uptime math, auth isolation."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from monitors.anomaly import compute_linear_slope, compute_risk_level, compute_z_score_anomaly
from monitors.badge import render_uptime_badge_svg
from monitors.checker import CheckResult
from monitors.incidents import apply_check_to_monitor
from monitors.models import Incident, Monitor
from monitors.stats import compute_uptime_percentage

User = get_user_model()


class IncidentStateMachineTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="alice", email="a@example.com", password="password123")
        self.monitor = Monitor.objects.create(
            user=self.user,
            name="Test API",
            url="https://example.com/health",
            current_status=Monitor.STATUS_UP,
        )

    def _result(self, is_up, offset_min=0, code=200, error=""):
        return CheckResult(
            checked_at=datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc) + timedelta(minutes=offset_min),
            status_code=code if is_up else None,
            response_time_ms=110.0 if is_up else 5000.0,
            is_up=is_up,
            content_ok=is_up,
            error=error,
        )

    def test_single_and_double_failure_do_not_open_incident(self):
        t1 = apply_check_to_monitor(self.monitor, self._result(False, 0, error="Timeout"))
        self.assertIsNone(t1.event)
        self.assertEqual(self.monitor.consecutive_failures, 1)
        self.assertEqual(self.monitor.current_status, Monitor.STATUS_UP)
        self.assertEqual(Incident.objects.count(), 0)

        t2 = apply_check_to_monitor(self.monitor, self._result(False, 1, error="Timeout"))
        self.assertIsNone(t2.event)
        self.assertEqual(self.monitor.consecutive_failures, 2)
        self.assertEqual(self.monitor.current_status, Monitor.STATUS_UP)
        self.assertEqual(Incident.objects.count(), 0)

    def test_three_consecutive_failures_open_incident_and_success_resolves(self):
        apply_check_to_monitor(self.monitor, self._result(False, 0, error="Connection refused"))
        apply_check_to_monitor(self.monitor, self._result(False, 1, error="Connection refused"))
        t3 = apply_check_to_monitor(self.monitor, self._result(False, 2, error="Connection refused"))

        self.assertEqual(t3.event, "opened")
        self.assertEqual(self.monitor.current_status, Monitor.STATUS_DOWN)
        self.assertEqual(Incident.objects.filter(status=Incident.STATUS_OPEN).count(), 1)

        # Fourth failure does not open a duplicate incident
        t4 = apply_check_to_monitor(self.monitor, self._result(False, 3, error="Connection refused"))
        self.assertIsNone(t4.event)
        self.assertEqual(Incident.objects.count(), 1)

        # First success resolves the incident and computes duration
        t5 = apply_check_to_monitor(self.monitor, self._result(True, 10, code=200))
        self.assertEqual(t5.event, "resolved")
        self.assertEqual(self.monitor.current_status, Monitor.STATUS_UP)
        self.assertEqual(self.monitor.consecutive_failures, 0)
        inc = Incident.objects.first()
        self.assertEqual(inc.status, Incident.STATUS_RESOLVED)
        self.assertEqual(inc.duration_seconds, 8 * 60)

    def test_success_resets_failure_streak_before_threshold(self):
        apply_check_to_monitor(self.monitor, self._result(False, 0, error="502"))
        apply_check_to_monitor(self.monitor, self._result(False, 1, error="502"))
        apply_check_to_monitor(self.monitor, self._result(True, 2, code=200))
        self.assertEqual(self.monitor.consecutive_failures, 0)
        apply_check_to_monitor(self.monitor, self._result(False, 3, error="502"))
        self.assertEqual(self.monitor.consecutive_failures, 1)
        self.assertEqual(Incident.objects.count(), 0)

    def test_maintenance_window_suppresses_incident_opening(self):
        apply_check_to_monitor(self.monitor, self._result(False, 0), in_maintenance=True)
        apply_check_to_monitor(self.monitor, self._result(False, 1), in_maintenance=True)
        t3 = apply_check_to_monitor(self.monitor, self._result(False, 2), in_maintenance=True)
        self.assertIsNone(t3.event)
        self.assertEqual(self.monitor.consecutive_failures, 0)
        self.assertEqual(Incident.objects.count(), 0)


class UptimeCalculationTests(TestCase):
    def test_uptime_percentage_cases(self):
        self.assertIsNone(compute_uptime_percentage(0, 0))
        self.assertEqual(compute_uptime_percentage(100, 100), 100.0)
        self.assertEqual(compute_uptime_percentage(999, 1000), 99.9)
        self.assertEqual(compute_uptime_percentage(0, 50), 0.0)
        self.assertEqual(compute_uptime_percentage(49, 50), 98.0)


class MonitorApiAuthIsolationTests(TestCase):
    def setUp(self):
        self.u1 = User.objects.create_user(username="u1", email="u1@example.com", password="password123")
        self.u2 = User.objects.create_user(username="u2", email="u2@example.com", password="password123")
        self.t1 = Token.objects.create(user=self.u1)
        self.m1 = Monitor.objects.create(user=self.u1, name="U1 API", url="https://u1.example.com")
        self.m2 = Monitor.objects.create(user=self.u2, name="U2 API", url="https://u2.example.com")
        self.client = APIClient()

    def test_unauthenticated_request_rejected(self):
        resp = self.client.get("/api/monitors/")
        self.assertEqual(resp.status_code, 401)

    @patch("monitors.views.get_bulk_monitor_summaries", return_value={})
    def test_user_only_sees_own_monitors(self, _mock_summaries):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.t1.key}")
        resp = self.client.get("/api/monitors/")
        self.assertEqual(resp.status_code, 200)
        names = [item["name"] for item in resp.data["results"]]
        self.assertEqual(names, ["U1 API"])

        # Accessing another user's monitor returns 404
        resp_other = self.client.get(f"/api/monitors/{self.m2.id}/")
        self.assertEqual(resp_other.status_code, 404)


class AnomalyAndRiskTests(TestCase):
    def test_z_score_requires_minimum_30_samples(self):
        samples = [100.0] * 25 + [105.0] * 4
        is_anom, z = compute_z_score_anomaly(900.0, samples)
        self.assertFalse(is_anom)
        self.assertEqual(z, 0.0)

    def test_z_score_flags_extreme_spike_and_ignores_normal_latency(self):
        samples = [100.0 + (i % 5) for i in range(40)]
        is_anom_normal, z_normal = compute_z_score_anomaly(104.0, samples)
        self.assertFalse(is_anom_normal)
        self.assertLess(z_normal, 3.0)

        is_anom_spike, z_spike = compute_z_score_anomaly(260.0, samples)
        self.assertTrue(is_anom_spike)
        self.assertGreater(z_spike, 3.0)

    def test_risk_level_from_slope_and_failure_rates(self):
        flat = [100.0, 102.0, 99.0, 101.0, 100.0]
        self.assertAlmostEqual(compute_linear_slope(flat), 0.0, delta=1.0)
        self.assertEqual(compute_risk_level(flat, 0.0, 0.0), Monitor.RISK_HEALTHY)

        rising = [100.0, 120.0, 145.0, 170.0, 195.0, 220.0]
        self.assertGreater(compute_linear_slope(rising), 15.0)
        self.assertEqual(compute_risk_level(rising, 0.0, 0.0), Monitor.RISK_WARNING)
        self.assertEqual(compute_risk_level(rising, 0.15, 0.01), Monitor.RISK_AT_RISK)
        self.assertEqual(compute_risk_level(flat, 0.0, 0.0, is_currently_down=True), Monitor.RISK_AT_RISK)


class BadgeSvgTests(TestCase):
    def test_badge_renders_valid_svg_with_percentage(self):
        svg = render_uptime_badge_svg(99.92)
        self.assertIn("<svg", svg)
        self.assertIn("uptime", svg)
        self.assertIn("99.9%", svg)
        self.assertIn("#2BD576", svg)

        pending = render_uptime_badge_svg(None)
        self.assertIn("pending", pending)


class DeploymentSecurityAndHealthTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    @patch("monitors.views.check_mongo_health", return_value=(True, "ok"))
    def test_health_endpoint_ok_when_db_and_mongo_up(self, _mock_mongo):
        resp = self.client.get("/api/health/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["status"], "ok")
        self.assertEqual(resp.data["django"], "ok")
        self.assertEqual(resp.data["sqlite"], "ok")
        self.assertEqual(resp.data["mongodb"], "ok")

    @patch("monitors.views.check_mongo_health", return_value=(False, "MongoDB is not running. Start the MongoDB service or set MONGO_URI."))
    def test_health_endpoint_503_when_mongo_down(self, _mock_mongo):
        resp = self.client.get("/api/health/")
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.data["status"], "degraded")
        self.assertEqual(resp.data["mongodb"], "error")

    def test_ssrf_blocks_private_and_loopback_when_disallowed(self):
        from monitors.checker import UnsafeTargetError, validate_url_target

        with self.assertRaises(UnsafeTargetError):
            validate_url_target("http://127.0.0.1:8000/health", allow_private=False)
        with self.assertRaises(UnsafeTargetError):
            validate_url_target("http://169.254.169.254/latest/meta-data/", allow_private=False)
        with self.assertRaises(UnsafeTargetError):
            validate_url_target("http://10.0.0.1/internal", allow_private=False)
        # Dev mode allows localhost
        validate_url_target("http://127.0.0.1:8000/health", allow_private=True)

    def test_login_view_uses_scoped_rate_throttle(self):
        from accounts.views import LoginView
        from rest_framework.throttling import ScopedRateThrottle

        self.assertIn(ScopedRateThrottle, LoginView.throttle_classes)
        self.assertEqual(LoginView.throttle_scope, "login")

    def test_spa_serve_blocks_path_traversal(self):
        from django.test import RequestFactory
        from config.frontend_serve import serve_spa

        req = RequestFactory().get("/../backend/config/settings.py")
        resp = serve_spa(req, path="../../backend/config/settings.py")
        self.assertEqual(resp.status_code, 404)


