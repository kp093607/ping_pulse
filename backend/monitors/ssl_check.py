"""SSL/TLS certificate expiry checker using stdlib socket + ssl."""

import socket
import ssl
import urllib.parse
from datetime import datetime, timezone


def check_ssl_expiry(url, timeout=6):
    """Return UTC expiration datetime for an HTTPS URL's TLS certificate, or None."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme.lower() != "https" or not parsed.hostname:
        return None

    host = parsed.hostname
    port = parsed.port or 443
    context = ssl.create_default_context()

    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            with context.wrap_socket(sock, server_hostname=host) as tls_sock:
                cert = tls_sock.getpeercert()
    except (OSError, ssl.SSLError, socket.timeout):
        return None

    not_after = cert.get("notAfter") if cert else None
    if not not_after:
        return None

    try:
        # Standard OpenSSL ASN.1 format: 'May 10 12:00:00 2027 GMT'
        expires = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z").replace(
            tzinfo=timezone.utc
        )
        return expires
    except ValueError:
        return None


def days_until_expiry(expires_at, now=None):
    """Return integer days remaining until expiry, or None."""
    if not expires_at:
        return None
    now = now or datetime.now(timezone.utc)
    return (expires_at - now).days
