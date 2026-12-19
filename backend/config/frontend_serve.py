"""Built-in SPA static file serving for single-origin deployments (e.g. Windows Waitress).

Uses only Django's built-in `django.views.static.serve` and stdlib `pathlib`.
Active only when `SERVE_FRONTEND=1`. On Linux VM deployments, Nginx serves
`frontend/dist` directly and `SERVE_FRONTEND` remains `0`.
"""

from pathlib import Path

from django.conf import settings
from django.http import HttpResponse, HttpResponseNotFound
from django.views.static import serve


def serve_spa(request, path=""):
    """Serve static assets from `frontend/dist` or fall back to `index.html`."""
    dist_dir = Path(settings.FRONTEND_DIST_DIR).resolve()
    if not dist_dir.exists():
        return HttpResponseNotFound(
            "Frontend build not found. Run `npm run build` in the frontend directory."
        )

    cleaned = (path or "").lstrip("/\\")
    if cleaned:
        candidate = (dist_dir / cleaned).resolve()
        # Prevent path traversal outside frontend/dist
        try:
            candidate.relative_to(dist_dir)
        except ValueError:
            return HttpResponseNotFound("Not found")

        if candidate.is_file():
            response = serve(request, cleaned, document_root=str(dist_dir))
            # Vite puts content-hashed bundles under assets/ — cache aggressively
            if cleaned.startswith("assets/") or cleaned.startswith("assets\\"):
                response["Cache-Control"] = "public, max-age=31536000, immutable"
            else:
                response["Cache-Control"] = "public, max-age=3600"
            return response

    index_file = dist_dir / "index.html"
    if not index_file.is_file():
        return HttpResponseNotFound("index.html not found in frontend/dist.")

    html = index_file.read_text(encoding="utf-8")
    response = HttpResponse(html, content_type="text/html; charset=utf-8")
    response["Cache-Control"] = "no-cache"
    return response
