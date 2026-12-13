"""Request logging: one line per request, `METHOD ROUTE STATUS [actor]`.

ROUTE is the matched route template (`/api/tickets/{ticket_id}`), never the raw
path or query, which may carry a Claim code. Headers and cookies are never read
here, so tokens, codes, passwords and cookies cannot reach the log. A router may
set `request.state.actor` (e.g. "vendor:3", "board:7") to have it logged too.
"""

import logging

from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("readyyet.request")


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
            route = getattr(scope.get("route"), "path", "<unmatched>")
            actor = getattr(scope.get("state", {}), "get", lambda _: None)("actor")
            line = f"{scope['method']} {route} {status}"
            logger.info(f"{line} {actor}" if actor else line)
