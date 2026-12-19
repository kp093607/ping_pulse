"""Alert dispatcher supporting Email, Telegram Bot API, and Discord webhooks.

Uses Django send_mail (console backend in dev) and stdlib urllib only.
Every alert attempt is recorded in MongoDB collection `alert_logs`.
"""

import json
import logging
import urllib.error
import urllib.request

from django.conf import settings
from django.core.mail import send_mail

from .models import AlertChannel
from .mongo import MongoUnavailableError, record_alert_log

logger = logging.getLogger(__name__)


def _post_json(url, payload, timeout=8):
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "PingPulse/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.getcode()


def _send_email(target, subject, message):
    send_mail(
        subject=subject,
        message=message,
        from_email=getattr(settings, "DEFAULT_FROM_EMAIL", "alerts@pingpulse.local"),
        recipient_list=[target],
        fail_silently=False,
    )
    return True, "Email queued via Django mail backend."


def _send_telegram(target, message):
    """Target format: '<bot_token>:<chat_id>' or '<bot_token>|<chat_id>'."""
    if "|" in target:
        token, chat_id = target.split("|", 1)
    elif ":" in target:
        # Telegram bot tokens contain a colon (e.g. 123456:ABC...), so split from the right
        token, chat_id = target.rsplit(":", 1)
    else:
        raise ValueError("Telegram target must be formatted as '<bot_token>|<chat_id>'.")

    token = token.strip()
    chat_id = chat_id.strip()
    if not token or not chat_id:
        raise ValueError("Both Telegram bot token and chat ID are required.")

    api_url = f"https://api.telegram.org/bot{token}/sendMessage"
    code = _post_json(api_url, {"chat_id": chat_id, "text": message})
    return 200 <= code < 300, f"Telegram API HTTP {code}"


def _send_discord(target, message):
    url = target.strip()
    if not url.startswith("https://"):
        raise ValueError("Discord webhook URL must start with https://")
    code = _post_json(url, {"content": message, "username": "PingPulse"})
    return 200 <= code < 300, f"Discord webhook HTTP {code}"


def send_alert_for_channel(channel, kind, monitor_id, subject, message):
    """Deliver an alert through one AlertChannel and write an audit log to MongoDB."""
    success = False
    detail = ""
    try:
        if channel.type == AlertChannel.TYPE_EMAIL:
            success, detail = _send_email(channel.target, subject, message)
        elif channel.type == AlertChannel.TYPE_TELEGRAM:
            success, detail = _send_telegram(channel.target, message)
        elif channel.type == AlertChannel.TYPE_DISCORD:
            success, detail = _send_discord(channel.target, message)
        else:
            detail = f"Unsupported channel type: {channel.type}"
    except (urllib.error.URLError, ValueError, OSError, Exception) as exc:
        success = False
        detail = str(exc)[:300]
        logger.warning("Alert delivery failed (%s): %s", channel.type, detail)

    try:
        record_alert_log(
            user_id=channel.user_id,
            monitor_id=monitor_id,
            channel=channel.type,
            kind=kind,
            success=success,
            message=message if success else f"{message} | error: {detail}",
        )
    except MongoUnavailableError:
        logger.warning("MongoDB unavailable while recording alert_log")

    return success, detail


def dispatch_alerts(monitor, kind, subject, message):
    """Send an alert to every enabled AlertChannel owned by monitor.user."""
    channels = list(AlertChannel.objects.filter(user=monitor.user, enabled=True))
    results = []
    for ch in channels:
        ok, detail = send_alert_for_channel(ch, kind, monitor.id, subject, message)
        results.append({"channel": ch.type, "target": ch.target, "success": ok, "detail": detail})
    return results
