"""Request logging: one line per request, `METHOD ROUTE STATUS [actor]`.

ROUTE is the matched route template (`/api/tickets/{ticket_id}`), never the raw
path or query, which may carry a Claim code. FastAPI's own doc pages (`/docs`,
`/openapi.json`) have no template, so those fixed paths are logged as they are;
any other unmatched path is `<unmatched>`. Headers and cookies are never read
here, so tokens, codes, passwords and cookies cannot reach the log. A router may
set `request.state.actor` (e.g. "vendor:3", "board:7") to have it logged too.
"""

import logging

from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("readyyet.request")

# FastAPI's doc routes are plain Starlette routes, which leave no `route` in the
# scope. Their paths are fixed and carry nothing secret.
_DOC_PATHS = frozenset({"/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"})


def route_template(scope: Scope) -> str:
    """The matched route template for logs (e.g. /api/tickets/{ticket_id}), never
    the raw path, which may carry a Claim code."""
    route = scope.get("route")
    if route is not None:
        return route.path
    if scope.get("path") in _DOC_PATHS:
        return scope["path"]
    return "<unmatched>"


class RequestLogMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        status = 500

        async def send_and_record(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_and_record)
        finally:
            route = route_template(scope)
            actor = getattr(scope.get("state", {}), "get", lambda _: None)("actor")
            line = f"{scope['method']} {route} {status}"
            logger.info(f"{line} {actor}" if actor else line)
