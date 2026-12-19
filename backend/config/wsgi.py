"""WSGI config for PingPulse (used by gunicorn on Linux and waitress on Windows)."""

import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
application = get_wsgi_application()

# Attempt idempotent MongoDB index creation on server startup (non-fatal warning if offline)
try:
    from monitors.mongo import ensure_startup_indexes

    ensure_startup_indexes()
except Exception:
    pass
