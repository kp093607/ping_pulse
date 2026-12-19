"""URL routes for PingPulse monitoring, alerts, reports, maintenance, and public status APIs."""

from django.urls import path

from .views import (
    AlertChannelDetailView,
    AlertChannelListCreateView,
    AlertChannelTestView,
    AlertLogListView,
    DashboardSummaryView,
    HealthCheckView,
    IncidentListView,
    MaintenanceDetailView,
    MaintenanceListCreateView,
    MonitorBadgeView,
    MonitorCheckNowView,
    MonitorDetailView,
    MonitorListCreateView,
    MonitorLogsView,
    MonitorPauseView,
    MonitorRecentChecksView,
    MonitorResumeView,
    MonitorStatsView,
    PublicStatusPageView,
    SlaReportView,
)

urlpatterns = [
    path("health/", HealthCheckView.as_view(), name="health-check"),
    path("dashboard/summary/", DashboardSummaryView.as_view(), name="dashboard-summary"),
    path("monitors/", MonitorListCreateView.as_view(), name="monitor-list"),
    path("monitors/<int:pk>/", MonitorDetailView.as_view(), name="monitor-detail"),
    path("monitors/<int:pk>/pause/", MonitorPauseView.as_view(), name="monitor-pause"),
    path("monitors/<int:pk>/resume/", MonitorResumeView.as_view(), name="monitor-resume"),
    path("monitors/<int:pk>/check-now/", MonitorCheckNowView.as_view(), name="monitor-check-now"),
    path("monitors/<int:pk>/logs/", MonitorLogsView.as_view(), name="monitor-logs"),
    path("monitors/<int:pk>/stats/", MonitorStatsView.as_view(), name="monitor-stats"),
    path(
        "monitors/<int:pk>/recent-checks/",
        MonitorRecentChecksView.as_view(),
        name="monitor-recent-checks",
    ),
    path("incidents/", IncidentListView.as_view(), name="incident-list"),
    path("alert-channels/", AlertChannelListCreateView.as_view(), name="alert-channel-list"),
    path(
        "alert-channels/<int:pk>/",
        AlertChannelDetailView.as_view(),
        name="alert-channel-detail",
    ),
    path(
        "alert-channels/<int:pk>/test/",
        AlertChannelTestView.as_view(),
        name="alert-channel-test",
    ),
    path("alert-logs/", AlertLogListView.as_view(), name="alert-logs"),
    path("reports/sla/", SlaReportView.as_view(), name="sla-report"),
    path("maintenance/", MaintenanceListCreateView.as_view(), name="maintenance-list"),
    path("maintenance/<int:pk>/", MaintenanceDetailView.as_view(), name="maintenance-detail"),
    path("status/<str:username>/", PublicStatusPageView.as_view(), name="public-status"),
    path("badge/<int:pk>.svg", MonitorBadgeView.as_view(), name="monitor-badge"),
]
