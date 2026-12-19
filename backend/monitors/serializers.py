"""Serializers for PingPulse monitors and incidents."""

from rest_framework import serializers

from .checker import UnsafeTargetError, validate_url_target
from .models import AlertChannel, Incident, MaintenanceWindow, Monitor


class MonitorSerializer(serializers.ModelSerializer):
    """Full serializer for creating, updating, and reading monitors."""

    uptime_percent = serializers.FloatField(read_only=True, default=None)
    avg_ms = serializers.FloatField(read_only=True, default=None)
    anomalies_24h = serializers.IntegerField(read_only=True, default=0)
    sparkline = serializers.ListField(read_only=True, default=list)
    ssl_days_remaining = serializers.SerializerMethodField()
    in_maintenance = serializers.BooleanField(read_only=True, default=False)

    class Meta:
        model = Monitor
        fields = [
            "id",
            "name",
            "url",
            "method",
            "expected_status",
            "interval_minutes",
            "timeout_seconds",
            "keyword",
            "is_active",
            "current_status",
            "consecutive_failures",
            "last_checked",
            "last_response_ms",
            "risk_level",
            "ssl_expires_at",
            "ssl_days_remaining",
            "created_at",
            "uptime_percent",
            "avg_ms",
            "anomalies_24h",
            "sparkline",
            "in_maintenance",
        ]
        read_only_fields = [
            "id",
            "is_active",
            "current_status",
            "consecutive_failures",
            "last_checked",
            "last_response_ms",
            "risk_level",
            "ssl_expires_at",
            "created_at",
        ]

    def get_ssl_days_remaining(self, obj):
        if not obj.ssl_expires_at:
            return None
        from django.utils import timezone

        delta = obj.ssl_expires_at - timezone.now()
        return delta.days

    def validate_url(self, value):
        url = value.strip()
        try:
            validate_url_target(url)
        except UnsafeTargetError as exc:
            raise serializers.ValidationError(str(exc)) from exc
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc
        return url

    def validate_interval_minutes(self, value):
        allowed = [c[0] for c in Monitor.INTERVAL_CHOICES]
        if value < 1:
            raise serializers.ValidationError("Check interval must be at least 1 minute.")
        if value not in allowed:
            raise serializers.ValidationError(
                f"Interval must be one of {', '.join(str(x) for x in allowed)} minutes."
            )
        return value

    def validate_timeout_seconds(self, value):
        if value < 1 or value > 60:
            raise serializers.ValidationError("Timeout must be between 1 and 60 seconds.")
        return value

    def validate_expected_status(self, value):
        if value < 100 or value > 599:
            raise serializers.ValidationError("Expected HTTP status must be between 100 and 599.")
        return value


class IncidentSerializer(serializers.ModelSerializer):
    """Read serializer for incidents with monitor metadata and computed duration."""

    monitor_id = serializers.IntegerField(source="monitor.id", read_only=True)
    monitor_name = serializers.CharField(source="monitor.name", read_only=True)
    monitor_url = serializers.CharField(source="monitor.url", read_only=True)
    duration_seconds = serializers.IntegerField(read_only=True)

    class Meta:
        model = Incident
        fields = [
            "id",
            "monitor_id",
            "monitor_name",
            "monitor_url",
            "started_at",
            "resolved_at",
            "status",
            "failure_reason",
            "summary",
            "duration_seconds",
        ]
        read_only_fields = fields


class AlertChannelSerializer(serializers.ModelSerializer):
    """Serializer for Email, Telegram, and Discord notification channels."""

    class Meta:
        model = AlertChannel
        fields = ["id", "type", "target", "enabled", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs):
        ch_type = attrs.get("type", getattr(self.instance, "type", ""))
        target = attrs.get("target", getattr(self.instance, "target", "")).strip()
        if not target:
            raise serializers.ValidationError({"target": "Target destination is required."})
        if ch_type == AlertChannel.TYPE_EMAIL and "@" not in target:
            raise serializers.ValidationError({"target": "Enter a valid email address."})
        if ch_type == AlertChannel.TYPE_DISCORD and not target.startswith("https://"):
            raise serializers.ValidationError(
                {"target": "Discord webhook URL must start with https://"}
            )
        if ch_type == AlertChannel.TYPE_TELEGRAM and ("|" not in target and ":" not in target):
            raise serializers.ValidationError(
                {"target": "Use format '<bot_token>|<chat_id>' for Telegram."}
            )
        attrs["target"] = target
        return attrs


class MaintenanceWindowSerializer(serializers.ModelSerializer):
    """Serializer for scheduled maintenance windows scoped to user's monitors."""

    monitor_name = serializers.CharField(source="monitor.name", read_only=True)

    class Meta:
        model = MaintenanceWindow
        fields = ["id", "monitor", "monitor_name", "starts_at", "ends_at", "note", "created_at"]
        read_only_fields = ["id", "monitor_name", "created_at"]

    def validate_monitor(self, value):
        request = self.context.get("request")
        if request and value.user_id != request.user.id:
            raise serializers.ValidationError("Monitor not found.")
        return value

    def validate(self, attrs):
        starts = attrs.get("starts_at")
        ends = attrs.get("ends_at")
        if starts and ends and ends <= starts:
            raise serializers.ValidationError({"ends_at": "End time must be after start time."})
        return attrs

