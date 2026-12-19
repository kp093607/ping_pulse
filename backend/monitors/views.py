"""REST API views for monitors, check data, incidents, and dashboard summary."""

from django.contrib.auth import get_user_model
from django.db import connection
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from pymongo import DESCENDING
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .alerts import send_alert_for_channel
from .badge import render_uptime_badge_svg
from .models import AlertChannel, Incident, MaintenanceWindow, Monitor
from .mongo import MongoUnavailableError, check_mongo_health, get_alert_logs
from .pagination import StandardPagination
from .pipeline import execute_monitor_check
from .reports import build_sla_report
from .serializers import (
    AlertChannelSerializer,
    IncidentSerializer,
    MaintenanceWindowSerializer,
    MonitorSerializer,
)
from .stats import (
    RANGE_CONFIG,
    get_bucketed_logs,
    get_bulk_monitor_summaries,
    get_daily_uptime_bars,
    get_dashboard_summary,
    get_monitor_stats,
    get_recent_checks,
)

User = get_user_model()


def _active_maintenance_ids(monitor_ids):
    if not monitor_ids:
        return set()
    now = timezone.now()
    from .models import MaintenanceWindow

    return set(
        MaintenanceWindow.objects.filter(
            monitor_id__in=monitor_ids, starts_at__lte=now, ends_at__gte=now
        ).values_list("monitor_id", flat=True)
    )


def _enrich_monitor(monitor, summary=None, maint_ids=None):
    summary = summary or {}
    monitor.uptime_percent = summary.get("uptime_percent")
    monitor.avg_ms = summary.get("avg_ms")
    monitor.anomalies_24h = summary.get("anomalies_24h", 0)
    monitor.sparkline = summary.get("sparkline", [])
    monitor.in_maintenance = monitor.id in (maint_ids or set())
    return monitor


class MonitorListCreateView(APIView):
    """GET /api/monitors/ and POST /api/monitors/"""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = Monitor.objects.filter(user=request.user)
        status_filter = request.query_params.get("status", "").upper()
        if status_filter in ("UP", "DOWN", "PAUSED", "UNKNOWN"):
            qs = qs.filter(current_status=status_filter)
        search = request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(name__icontains=search) | qs.filter(url__icontains=search)
            qs = qs.distinct()

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        monitors = list(page)
        mids = [m.id for m in monitors]

        summaries = {}
        try:
            summaries = get_bulk_monitor_summaries(mids)
        except MongoUnavailableError:
            summaries = {}

        maint_ids = _active_maintenance_ids(mids)
        for m in monitors:
            _enrich_monitor(m, summaries.get(m.id), maint_ids)

        serializer = MonitorSerializer(monitors, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        serializer = MonitorSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        monitor = serializer.save(user=request.user)
        _enrich_monitor(monitor)
        return Response(MonitorSerializer(monitor).data, status=status.HTTP_201_CREATED)


class MonitorDetailView(APIView):
    """GET/PUT/DELETE /api/monitors/<id>/"""

    permission_classes = [IsAuthenticated]

    def _get_object(self, request, pk):
        return get_object_or_404(Monitor, pk=pk, user=request.user)

    def get(self, request, pk):
        monitor = self._get_object(request, pk)
        summaries = {}
        try:
            summaries = get_bulk_monitor_summaries([monitor.id])
        except MongoUnavailableError:
            summaries = {}
        maint_ids = _active_maintenance_ids([monitor.id])
        _enrich_monitor(monitor, summaries.get(monitor.id), maint_ids)
        return Response(MonitorSerializer(monitor).data)

    def put(self, request, pk):
        monitor = self._get_object(request, pk)
        serializer = MonitorSerializer(monitor, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        monitor = serializer.save()
        maint_ids = _active_maintenance_ids([monitor.id])
        _enrich_monitor(monitor, maint_ids=maint_ids)
        return Response(MonitorSerializer(monitor).data)

    def delete(self, request, pk):
        monitor = self._get_object(request, pk)
        monitor.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MonitorPauseView(APIView):
    """POST /api/monitors/<id>/pause/"""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        monitor = get_object_or_404(Monitor, pk=pk, user=request.user)
        monitor.is_active = False
        monitor.current_status = Monitor.STATUS_PAUSED
        monitor.save(update_fields=["is_active", "current_status"])
        _enrich_monitor(monitor)
        return Response(MonitorSerializer(monitor).data)


class MonitorResumeView(APIView):
    """POST /api/monitors/<id>/resume/"""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        monitor = get_object_or_404(Monitor, pk=pk, user=request.user)
        monitor.is_active = True
        monitor.current_status = (
            Monitor.STATUS_DOWN if monitor.consecutive_failures >= 3 else Monitor.STATUS_UNKNOWN
        )
        monitor.save(update_fields=["is_active", "current_status"])
        _enrich_monitor(monitor)
        return Response(MonitorSerializer(monitor).data)


class MonitorCheckNowView(APIView):
    """POST /api/monitors/<id>/check-now/"""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        monitor = get_object_or_404(Monitor, pk=pk, user=request.user)
        outcome = execute_monitor_check(monitor)
        res = outcome["result"]
        transition = outcome["transition"]
        monitor.refresh_from_db()
        maint_ids = _active_maintenance_ids([monitor.id])
        _enrich_monitor(monitor, maint_ids=maint_ids)
        return Response(
            {
                "monitor": MonitorSerializer(monitor).data,
                "check": {
                    "checked_at": res.checked_at.isoformat(),
                    "status_code": res.status_code,
                    "response_time_ms": res.response_time_ms,
                    "is_up": res.is_up,
                    "content_ok": res.content_ok,
                    "is_anomaly": outcome["is_anomaly"],
                    "in_maintenance": outcome["in_maintenance"],
                    "error": res.error,
                },
                "incident_event": transition.event,
            }
        )


class MonitorLogsView(APIView):
    """GET /api/monitors/<id>/logs/?range=1h|24h|7d|30d"""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        monitor = get_object_or_404(Monitor, pk=pk, user=request.user)
        range_key = request.query_params.get("range", "24h")
        if range_key not in RANGE_CONFIG:
            range_key = "24h"
        try:
            points = get_bucketed_logs(monitor.id, range_key=range_key)
        except MongoUnavailableError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response({"range": range_key, "points": points})


class MonitorStatsView(APIView):
    """GET /api/monitors/<id>/stats/?days=30"""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        monitor = get_object_or_404(Monitor, pk=pk, user=request.user)
        try:
            days = max(1, min(90, int(request.query_params.get("days", "30"))))
        except ValueError:
            days = 30
        try:
            data = get_monitor_stats(monitor.id, days=days)
        except MongoUnavailableError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response(data)


class MonitorRecentChecksView(APIView):
    """GET /api/monitors/<id>/recent-checks/?limit=90"""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        monitor = get_object_or_404(Monitor, pk=pk, user=request.user)
        try:
            limit = max(1, min(200, int(request.query_params.get("limit", "90"))))
        except ValueError:
            limit = 90
        try:
            checks = get_recent_checks(monitor.id, limit=limit)
        except MongoUnavailableError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response({"results": checks})


class IncidentListView(APIView):
    """GET /api/incidents/?status=open|resolved&monitor=<id>"""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = Incident.objects.filter(monitor__user=request.user).select_related("monitor")
        inc_status = request.query_params.get("status", "").lower()
        if inc_status in (Incident.STATUS_OPEN, Incident.STATUS_RESOLVED):
            qs = qs.filter(status=inc_status)
        monitor_id = request.query_params.get("monitor", "").strip()
        if monitor_id.isdigit():
            qs = qs.filter(monitor_id=int(monitor_id))

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        serializer = IncidentSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class DashboardSummaryView(APIView):
    """GET /api/dashboard/summary/"""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        monitors = list(Monitor.objects.filter(user=request.user))
        total = len(monitors)
        up_count = sum(1 for m in monitors if m.current_status == Monitor.STATUS_UP)
        down_count = sum(1 for m in monitors if m.current_status == Monitor.STATUS_DOWN)
        paused_count = sum(1 for m in monitors if m.current_status == Monitor.STATUS_PAUSED)
        at_risk_count = sum(
            1 for m in monitors if m.risk_level in (Monitor.RISK_WARNING, Monitor.RISK_AT_RISK)
        )
        open_incidents_qs = Incident.objects.filter(
            monitor__user=request.user, status=Incident.STATUS_OPEN
        ).select_related("monitor")
        open_incidents = list(open_incidents_qs[:5])
        open_incident_count = open_incidents_qs.count()

        mongo_available = True
        agg = {"uptime_percent": None, "avg_ms": None, "checks_30d": 0, "anomalies_24h": 0}
        try:
            agg = get_dashboard_summary(request.user.id, [m.id for m in monitors], days=30)
        except MongoUnavailableError:
            mongo_available = False

        return Response(
            {
                "monitors_total": total,
                "monitors_up": up_count,
                "monitors_down": down_count,
                "monitors_paused": paused_count,
                "monitors_at_risk": at_risk_count,
                "open_incidents": open_incident_count,
                "open_incident_list": IncidentSerializer(open_incidents, many=True).data,
                "uptime_30d": agg["uptime_percent"],
                "avg_response_ms": agg["avg_ms"],
                "checks_30d": agg["checks_30d"],
                "anomalies_24h": agg["anomalies_24h"],
                "mongo_available": mongo_available,
            }
        )


class AlertChannelListCreateView(APIView):
    """GET/POST /api/alert-channels/"""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = AlertChannel.objects.filter(user=request.user)
        return Response({"results": AlertChannelSerializer(qs, many=True).data})

    def post(self, request):
        serializer = AlertChannelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        channel = serializer.save(user=request.user)
        return Response(AlertChannelSerializer(channel).data, status=status.HTTP_201_CREATED)


class AlertChannelDetailView(APIView):
    """PUT/DELETE /api/alert-channels/<id>/"""

    permission_classes = [IsAuthenticated]

    def put(self, request, pk):
        channel = get_object_or_404(AlertChannel, pk=pk, user=request.user)
        serializer = AlertChannelSerializer(channel, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        channel = serializer.save()
        return Response(AlertChannelSerializer(channel).data)

    def delete(self, request, pk):
        channel = get_object_or_404(AlertChannel, pk=pk, user=request.user)
        channel.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AlertChannelTestView(APIView):
    """POST /api/alert-channels/<id>/test/"""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        channel = get_object_or_404(AlertChannel, pk=pk, user=request.user)
        subject = "[PingPulse Test] Alert channel verification"
        message = (
            f"This is a test alert from PingPulse for your {channel.type} channel "
            f"({channel.target})."
        )
        ok, detail = send_alert_for_channel(
            channel, kind="test", monitor_id=None, subject=subject, message=message
        )
        return Response(
            {"success": ok, "detail": detail},
            status=status.HTTP_200_OK if ok else status.HTTP_502_BAD_GATEWAY,
        )


class AlertLogListView(APIView):
    """GET /api/alert-logs/ — recent alert delivery logs from MongoDB."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            col = get_alert_logs()
            cursor = (
                col.find({"user_id": request.user.id}, {"_id": 0})
                .sort("sent_at", DESCENDING)
                .limit(50)
            )
            results = []
            for doc in cursor:
                sent = doc.get("sent_at")
                results.append(
                    {
                        "monitor_id": doc.get("monitor_id"),
                        "channel": doc.get("channel"),
                        "kind": doc.get("kind"),
                        "sent_at": sent.isoformat() if hasattr(sent, "isoformat") else sent,
                        "success": bool(doc.get("success")),
                        "message": doc.get("message", ""),
                    }
                )
            return Response({"results": results})
        except MongoUnavailableError as exc:
            return Response({"detail": str(exc), "results": []}, status=status.HTTP_503_SERVICE_UNAVAILABLE)


class SlaReportView(APIView):
    """GET /api/reports/sla/?month=YYYY-MM"""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        month = request.query_params.get("month", "").strip() or None
        try:
            report = build_sla_report(request.user, month_str=month)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(report)


class MaintenanceListCreateView(APIView):
    """GET/POST /api/maintenance/"""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = MaintenanceWindow.objects.filter(monitor__user=request.user).select_related("monitor")
        monitor_id = request.query_params.get("monitor", "").strip()
        if monitor_id.isdigit():
            qs = qs.filter(monitor_id=int(monitor_id))
        return Response({"results": MaintenanceWindowSerializer(qs, many=True).data})

    def post(self, request):
        serializer = MaintenanceWindowSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        window = serializer.save()
        return Response(MaintenanceWindowSerializer(window).data, status=status.HTTP_201_CREATED)


class MaintenanceDetailView(APIView):
    """DELETE /api/maintenance/<id>/"""

    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        window = get_object_or_404(MaintenanceWindow, pk=pk, monitor__user=request.user)
        window.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PublicStatusPageView(APIView):
    """GET /api/status/<username>/ — unauthenticated public status page payload."""

    permission_classes = [AllowAny]

    def get(self, request, username):
        owner = get_object_or_404(User, username__iexact=username)
        monitors = list(Monitor.objects.filter(user=owner).exclude(current_status=Monitor.STATUS_PAUSED))

        mongo_available = True
        summaries = {}
        try:
            summaries = get_bulk_monitor_summaries([m.id for m in monitors], days=90, sparkline_points=1)
        except MongoUnavailableError:
            mongo_available = False

        monitor_items = []
        down_count = 0
        degraded_count = 0
        for m in monitors:
            if m.current_status == Monitor.STATUS_DOWN:
                down_count += 1
            elif m.risk_level == Monitor.RISK_AT_RISK:
                degraded_count += 1

            bars = []
            if mongo_available:
                try:
                    bars = get_daily_uptime_bars(m.id, days=90)
                except MongoUnavailableError:
                    mongo_available = False

            monitor_items.append(
                {
                    "id": m.id,
                    "name": m.name,
                    "current_status": m.current_status,
                    "uptime_90d": summaries.get(m.id, {}).get("uptime_percent"),
                    "last_response_ms": m.last_response_ms,
                    "last_checked": m.last_checked.isoformat() if m.last_checked else None,
                    "daily_bars": bars,
                }
            )

        if down_count > 0:
            overall = "outage"
            overall_label = f"{down_count} service{'s' if down_count > 1 else ''} experiencing outage"
        elif degraded_count > 0:
            overall = "degraded"
            overall_label = "Partial performance degradation"
        elif monitors:
            overall = "operational"
            overall_label = "All systems operational"
        else:
            overall = "operational"
            overall_label = "No public monitors configured"

        recent_incidents = Incident.objects.filter(monitor__user=owner).select_related("monitor")[:10]

        return Response(
            {
                "username": owner.username,
                "overall_status": overall,
                "overall_label": overall_label,
                "updated_at": timezone.now().isoformat(),
                "mongo_available": mongo_available,
                "monitors": monitor_items,
                "recent_incidents": IncidentSerializer(recent_incidents, many=True).data,
            }
        )


class MonitorBadgeView(APIView):
    """GET /api/badge/<monitor_id>.svg — embeddable server-side SVG uptime badge."""

    permission_classes = [AllowAny]

    def get(self, request, pk):
        monitor = get_object_or_404(Monitor, pk=pk)
        uptime = None
        try:
            st = get_monitor_stats(monitor.id, days=30)
            uptime = st.get("uptime_percent")
        except MongoUnavailableError:
            uptime = None
        svg = render_uptime_badge_svg(uptime, label="uptime")
        resp = HttpResponse(svg, content_type="image/svg+xml; charset=utf-8")
        resp["Cache-Control"] = "public, max-age=60"
        return resp


class HealthCheckView(APIView):
    """GET /api/health/ — unauthenticated health probe for Django, SQLite & MongoDB."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        sqlite_ok = True
        sqlite_detail = "ok"
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except Exception as exc:
            sqlite_ok = False
            sqlite_detail = str(exc)[:200]

        mongo_ok, mongo_detail = check_mongo_health()
        all_ok = sqlite_ok and mongo_ok

        return Response(
            {
                "status": "ok" if all_ok else "degraded",
                "django": "ok",
                "sqlite": "ok" if sqlite_ok else "error",
                "mongodb": "ok" if mongo_ok else "error",
                "details": {
                    "sqlite": sqlite_detail,
                    "mongodb": mongo_detail,
                },
                "timestamp": timezone.now().isoformat(),
            },
            status=status.HTTP_200_OK if all_ok else status.HTTP_503_SERVICE_UNAVAILABLE,
        )


