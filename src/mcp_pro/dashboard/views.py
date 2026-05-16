"""Dashboard views — serves the React SPA from dist/."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, HTMLResponse


def create_dashboard_view_router(dashboard_dir: Path) -> APIRouter:
    """Create router serving the React SPA and its assets."""
    router = APIRouter()

    dist_dir = dashboard_dir / "dist"
    assets_dir = dist_dir / "assets"

    # Redirect bare root to the SPA
    @router.get("/")
    def root_redirect() -> HTMLResponse:
        return HTMLResponse(
            content='<html><head><meta http-equiv="refresh" content="0;url=/app/"></head></html>',
            headers={"Location": "/app/"},
        )

    @router.get("/app/assets/{file_path:path}")
    def spa_asset(file_path: str) -> FileResponse:
        full_path = assets_dir / file_path
        if not full_path.exists() or not full_path.is_file():
            return FileResponse(full_path, status_code=404)
        media_type = None
        if file_path.endswith(".js"):
            media_type = "application/javascript"
        elif file_path.endswith(".css"):
            media_type = "text/css"
        return FileResponse(full_path, media_type=media_type)

    # SPA fallback — all /app/* routes serve index.html (React Router handles the rest)
    @router.get("/app/{path:path}", response_class=HTMLResponse)
    def spa_fallback(path: str = "") -> HTMLResponse:
        spa_index = dist_dir / "index.html"
        if not spa_index.exists():
            return HTMLResponse(
                content=(
                    "<html><body><h1>Frontend not built</h1>"
                    "<p>Run: <code>just frontend-build</code></p></body></html>"
                ),
                status_code=200,
            )
        html = spa_index.read_text(encoding="utf-8")
        response = HTMLResponse(content=html)
        response.headers["Cache-Control"] = "no-store, max-age=0"
        return response

    return router
