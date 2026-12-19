"""Django admin registrations for PingPulse models."""

from django.contrib import admin

from .models import AlertChannel, Incident, MaintenanceWindow, Monitor


@admin.register(Monitor)
class MonitorAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "url", "current_status", "risk_level", "last_response_ms", "is_active")
    list_filter = ("current_status", "risk_level", "is_active", "method")
    search_fields = ("name", "url", "user__username")


@admin.register(Incident)
class IncidentAdmin(admin.ModelAdmin):
    list_display = ("monitor", "status", "started_at", "resolved_at", "failure_reason")
    list_filter = ("status",)
    search_fields = ("monitor__name", "failure_reason")


@admin.register(AlertChannel)
class AlertChannelAdmin(admin.ModelAdmin):
    list_display = ("user", "type", "target", "enabled")
    list_filter = ("type", "enabled")


@admin.register(MaintenanceWindow)
class MaintenanceWindowAdmin(admin.ModelAdmin):
    list_display = ("monitor", "starts_at", "ends_at", "note")
