"""Attempt limits: one shared mechanism for counting failed attempts.

A `FailedAttemptLimit` counts failures per client key in fixed `WINDOW`s: check
before the action (429 with the limit's own error once the count has reached
its threshold, so even a valid attempt is refused until the window ends), and
record after a failure. Successes are never counted.

The key is the limit's prefix, the client address and any extra parts, e.g.
`claim-ip:<address>`. The address is Cloudflare's `CF-Connecting-IP` header
only when `Settings.behind_cloudflare` is on (the Worker sets it; Cloudflare
sets the header and overwrites any the client sent). Otherwise it is the
connection's peer address, since any client can send that header itself. Only
the key's HMAC is stored, in the `failed_attempts` table through the Store, so
this works on D1 with no extra service: one extra read per attempt, and two
writes on a failure. Recording a failure also drops every row from earlier
windows, whatever its limit, which is why every limit uses this module's one
`WINDOW` rather than its own. The check and the count are separate statements, not one atomic
step, so a burst of concurrent attempts can go slightly past the threshold.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from fastapi import Request

from readyyet.auth import iso, settings_of, token_hash
from readyyet.db import Store
from readyyet.errors import ApiError


def client_address(request: Request) -> str:
    """The client's address as the attempt limits see it."""
    address = request.headers.get("cf-connecting-ip") if settings_of(request).behind_cloudflare else None
    if not address:
        address = request.client.host if request.client else "unknown"
    return address


WINDOW = timedelta(minutes=10)
"""The one window length every limit counts in (see the module docstring)."""

WINDOW_MINUTES = int(WINDOW.total_seconds() // 60)
"""`WINDOW` in whole minutes, for API descriptions."""


@dataclass(frozen=True)
class FailedAttemptLimit:
    prefix: str
    threshold: int
    code: str
    message: str

    def _key(self, request: Request, parts: tuple[str, ...]) -> str:
        raw = ":".join((self.prefix, client_address(request), *parts))
        return token_hash(settings_of(request), raw)

    def _window_start(self, now: datetime) -> str:
        seconds = int(WINDOW.total_seconds())
        epoch = int(now.timestamp()) // seconds * seconds
        return iso(datetime.fromtimestamp(epoch, UTC))

    async def check(self, request: Request, store: Store, now: datetime, *parts: str) -> None:
        """Raise 429 with this limit's error if the key is over the threshold."""
        count = await store.failed_attempts(
            key=self._key(request, parts), window_start=self._window_start(now)
        )
        if count >= self.threshold:
            raise ApiError(429, self.code, self.message)

    async def record_failure(self, request: Request, store: Store, now: datetime, *parts: str) -> None:
        """Count one failed attempt against the key."""
        await store.record_failed_attempt(
            key=self._key(request, parts), window_start=self._window_start(now)
        )
