"""HTTP/HTTPS ping engine using Python standard library only.

Handles latency measurement (time.perf_counter), status code verification,
optional body keyword matching, error classification (timeout, DNS, SSL,
connection refused), and optional SSRF protection against private/loopback IPs.
"""

import ipaddress
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone

from django.conf import settings
from django.utils import timezone as dj_timezone

MAX_BODY_BYTES = 256 * 1024  # Read at most 256 KB for keyword matching
USER_AGENT = "PingPulse/1.0 (+uptime-monitor)"


class UnsafeTargetError(ValueError):
    """Raised when a URL resolves to a blocked private/loopback address."""


@dataclass
class CheckResult:
    checked_at: datetime
    status_code: int | None
    response_time_ms: float
    is_up: bool
    content_ok: bool
    error: str = ""
    ssl_expires_at: datetime | None = None


def validate_url_target(url, allow_private=None):
    """Validate URL scheme, hostname, and (when enforced) public IP target."""
    if allow_private is None:
        allow_private = getattr(settings, "ALLOW_PRIVATE_TARGETS", True)

    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("URL must start with http:// or https://")
    hostname = parsed.hostname
    if not hostname:
        raise ValueError("URL must include a valid hostname.")

    if not allow_private:
        _assert_public_hostname(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))


def _assert_public_hostname(hostname, port):
    """Block loopback, private, link-local, multicast, and reserved IP targets."""
    try:
        infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise UnsafeTargetError(f"DNS lookup failed for {hostname}: {exc}") from exc

    if not infos:
        raise UnsafeTargetError(f"No DNS records found for {hostname}")

    for info in infos:
        raw_ip = info[4][0]
        ip_obj = ipaddress.ip_address(raw_ip)
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
        ):
            raise UnsafeTargetError(
                f"Blocked target {hostname} resolving to non-public address {raw_ip}"
            )


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Re-validates redirect destinations when SSRF protection is enabled."""

    def __init__(self, allow_private):
        self.allow_private = allow_private

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_url_target(newurl, allow_private=self.allow_private)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _classify_url_error(exc):
    """Convert urllib/socket/ssl exceptions into concise, readable reasons."""
    reason = getattr(exc, "reason", exc)
    if isinstance(reason, socket.timeout) or isinstance(reason, TimeoutError):
        return "Request timed out"
    if isinstance(reason, ssl.SSLCertVerificationError):
        return f"SSL certificate error: {reason.verify_message or reason}"
    if isinstance(reason, ssl.SSLError):
        return f"SSL error: {reason}"
    if isinstance(reason, socket.gaierror):
        return "DNS resolution failed"
    if isinstance(reason, ConnectionRefusedError):
        return "Connection refused"
    text = str(reason)
    if "timed out" in text.lower():
        return "Request timed out"
    if "connection refused" in text.lower():
        return "Connection refused"
    if "name or service not known" in text.lower() or "getaddrinfo failed" in text.lower():
        return "DNS resolution failed"
    return text[:240] or "Connection failed"


def is_in_maintenance(monitor, now=None):
    """Return True if the monitor currently has an active maintenance window."""
    now = now or dj_timezone.now()
    return monitor.maintenance_windows.filter(starts_at__lte=now, ends_at__gte=now).exists()


def perform_check(monitor):
    """Execute a single HTTP/HTTPS check against a Monitor and return CheckResult."""
    now = datetime.now(timezone.utc)
    allow_private = getattr(settings, "ALLOW_PRIVATE_TARGETS", True)

    try:
        validate_url_target(monitor.url, allow_private=allow_private)
    except (ValueError, UnsafeTargetError) as exc:
        return CheckResult(
            checked_at=now,
            status_code=None,
            response_time_ms=0.0,
            is_up=False,
            content_ok=False,
            error=str(exc)[:240],
        )

    method = (monitor.method or "GET").upper()
    data = b"" if method == "POST" else None
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    req = urllib.request.Request(monitor.url, data=data, headers=headers, method=method)

    handlers = [_SafeRedirectHandler(allow_private=allow_private)]
    if monitor.url.lower().startswith("https://"):
        ctx = ssl.create_default_context()
        handlers.append(urllib.request.HTTPSHandler(context=ctx))
    opener = urllib.request.build_opener(*handlers)

    status_code = None
    body_bytes = b""
    error = ""
    start = time.perf_counter()

    try:
        with opener.open(req, timeout=max(1, int(monitor.timeout_seconds))) as resp:
            status_code = resp.getcode()
            if monitor.keyword and method != "HEAD":
                body_bytes = resp.read(MAX_BODY_BYTES)
    except urllib.error.HTTPError as exc:
        status_code = exc.code
        try:
            if monitor.keyword and method != "HEAD":
                body_bytes = exc.read(MAX_BODY_BYTES)
        except Exception:
            body_bytes = b""
        if status_code != monitor.expected_status:
            error = f"Expected HTTP {monitor.expected_status}, got {status_code}"
    except (urllib.error.URLError, socket.timeout, TimeoutError, ssl.SSLError, OSError) as exc:
        error = _classify_url_error(exc)

    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)

    content_ok = True
    if not error and status_code == monitor.expected_status:
        if monitor.keyword and method != "HEAD":
            decoded = body_bytes.decode("utf-8", errors="replace")
            if monitor.keyword not in decoded:
                content_ok = False
                error = f"Keyword not found: {monitor.keyword[:80]}"
        is_up = content_ok
    else:
        is_up = False
        if not error and status_code is not None:
            error = f"Expected HTTP {monitor.expected_status}, got {status_code}"
        if monitor.keyword and status_code != monitor.expected_status:
            content_ok = False

    return CheckResult(
        checked_at=now,
        status_code=status_code,
        response_time_ms=elapsed_ms,
        is_up=is_up,
        content_ok=content_ok,
        error=error,
    )
