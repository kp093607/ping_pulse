"""Root URL configuration for PingPulse."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path

from .frontend_serve import serve_spa

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/", include("monitors.urls")),
]

# When SERVE_FRONTEND=1 (e.g. Windows Waitress single-origin mode), serve React build from Django
if getattr(settings, "SERVE_FRONTEND", False):
    urlpatterns += [
        re_path(r"^(?!api/|admin/)(?P<path>.*)$", serve_spa, name="spa-frontend"),
    ]
