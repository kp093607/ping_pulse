"""SQLite models for PingPulse configuration, incidents, alerts, and maintenance."""

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Monitor(models.Model):
    """An HTTP/HTTPS endpoint monitored periodically by PingPulse."""

    METHOD_GET = "GET"
    METHOD_HEAD = "HEAD"
    METHOD_POST = "POST"
    METHOD_CHOICES = [
        (METHOD_GET, "GET"),
        (METHOD_HEAD, "HEAD"),
        (METHOD_POST, "POST"),
    ]

    STATUS_UP = "UP"
    STATUS_DOWN = "DOWN"
    STATUS_PAUSED = "PAUSED"
    STATUS_UNKNOWN = "UNKNOWN"
    STATUS_CHOICES = [
        (STATUS_UP, "Up"),
        (STATUS_DOWN, "Down"),
        (STATUS_PAUSED, "Paused"),
        (STATUS_UNKNOWN, "Unknown"),
    ]

    RISK_HEALTHY = "HEALTHY"
    RISK_WARNING = "WARNING"
    RISK_AT_RISK = "AT_RISK"
    RISK_CHOICES = [
        (RISK_HEALTHY, "Healthy"),
        (RISK_WARNING, "Warning"),
        (RISK_AT_RISK, "At Risk"),
    ]

    INTERVAL_CHOICES = [
        (1, "1 minute"),
        (2, "2 minutes"),
        (5, "5 minutes"),
        (10, "10 minutes"),
        (30, "30 minutes"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="monitors",
    )
    name = models.CharField(max_length=120)
    url = models.URLField(max_length=500)
    method = models.CharField(max_length=8, choices=METHOD_CHOICES, default=METHOD_GET)
    expected_status = models.PositiveIntegerField(default=200)
    interval_minutes = models.PositiveIntegerField(
        choices=INTERVAL_CHOICES,
        default=1,
        validators=[MinValueValidator(1)],
    )
    timeout_seconds = models.PositiveIntegerField(
        default=10,
        validators=[MinValueValidator(1)],
    )
    keyword = models.CharField(max_length=255, blank=True, default="")
    is_active = models.BooleanField(default=True)
    current_status = models.CharField(
        max_length=12, choices=STATUS_CHOICES, default=STATUS_UNKNOWN
    )
    consecutive_failures = models.PositiveIntegerField(default=0)
    last_checked = models.DateTimeField(null=True, blank=True)
    last_response_ms = models.FloatField(null=True, blank=True)
    risk_level = models.CharField(
        max_length=12, choices=RISK_CHOICES, default=RISK_HEALTHY
    )
    ssl_expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "is_active"], name="mon_user_active_idx"),
            models.Index(fields=["user", "current_status"], name="mon_user_status_idx"),
            models.Index(fields=["is_active", "last_checked"], name="mon_due_idx"),
        ]

    def __str__(self):
        return f"{self.name} ({self.current_status})"

    def is_due(self, now=None):
        """Return True when an active monitor has reached its next check interval."""
        if not self.is_active:
            return False
        now = now or timezone.now()
        if self.last_checked is None:
            return True
        elapsed = (now - self.last_checked).total_seconds()
        return elapsed >= self.interval_minutes * 60


class Incident(models.Model):
    """Represents a downtime incident opened after 3 consecutive check failures."""

    STATUS_OPEN = "open"
    STATUS_RESOLVED = "resolved"
    STATUS_CHOICES = [
        (STATUS_OPEN, "Open"),
        (STATUS_RESOLVED, "Resolved"),
    ]

    monitor = models.ForeignKey(
        Monitor,
        on_delete=models.CASCADE,
        related_name="incidents",
    )
    started_at = models.DateTimeField(default=timezone.now)
    resolved_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default=STATUS_OPEN)
    failure_reason = models.CharField(max_length=500, blank=True, default="")
    summary = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-started_at"]
        indexes = [
            models.Index(fields=["monitor", "status"], name="inc_mon_status_idx"),
            models.Index(fields=["status", "started_at"], name="inc_status_start_idx"),
        ]

    def __str__(self):
        return f"{self.monitor.name} — {self.status} ({self.started_at:%Y-%m-%d %H:%M})"

    @property
    def duration_seconds(self):
        end = self.resolved_at or timezone.now()
        return max(0, int((end - self.started_at).total_seconds()))


class AlertChannel(models.Model):
    """Notification destination configured by a user."""

    TYPE_EMAIL = "email"
    TYPE_TELEGRAM = "telegram"
    TYPE_DISCORD = "discord"
    TYPE_CHOICES = [
        (TYPE_EMAIL, "Email"),
        (TYPE_TELEGRAM, "Telegram"),
        (TYPE_DISCORD, "Discord"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="alert_channels",
    )
    type = models.CharField(max_length=16, choices=TYPE_CHOICES)
    target = models.CharField(max_length=500)
    enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "enabled"], name="alert_user_enabled_idx"),
        ]

    def __str__(self):
        return f"{self.type}: {self.target}"


class MaintenanceWindow(models.Model):
    """Scheduled window where alerts are suppressed and checks skip uptime math."""

    monitor = models.ForeignKey(
        Monitor,
        on_delete=models.CASCADE,
        related_name="maintenance_windows",
    )
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    note = models.CharField(max_length=300, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-starts_at"]
        indexes = [
            models.Index(fields=["monitor", "starts_at", "ends_at"], name="maint_mon_range_idx"),
        ]

    def __str__(self):
        return f"{self.monitor.name} ({self.starts_at:%Y-%m-%d %H:%M} → {self.ends_at:%Y-%m-%d %H:%M})"
