"""Serve the built front end (frontend/dist) at the same address as the API.

Installed as the router's fallback, so it only sees requests no API route
matched. Files are served as-is; paths without a file extension get index.html
so the front end's own routes (e.g. /vendor, /claim/...) work on reload.
"""

from pathlib import Path

from starlette.responses import FileResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from readyyet.errors import error_response


def frontend_fallback(static_dir: Path) -> ASGIApp:
    root = static_dir.resolve()

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        response = _respond(root, scope)
        await response(scope, receive, send)

    return app


def _respond(root: Path, scope: Scope):
    path = scope["path"].lstrip("/")
    if scope["method"] not in ("GET", "HEAD") or path == "api" or path.startswith("api/"):
        return error_response(404, "not_found", "Not found.")

    candidate = (root / path).resolve()
    if path and candidate.is_relative_to(root) and candidate.is_file():
        return FileResponse(candidate)
    if Path(path).suffix:
        return error_response(404, "not_found", "Not found.")

    index = root / "index.html"
    if not index.is_file():
        return error_response(
            503,
            "frontend_not_built",
            "The front end is not built. Run `uv run serve`, or `npm run build` in frontend/.",
        )
    return FileResponse(index)
