"""The Claim limit: slows down guessing Claim codes.

Each client address may send at most `LIMIT` unknown Claim codes per fixed
`WINDOW`. Only unknown codes count, so Customers sharing one address (a
carrier's NAT, the Market's Wi-Fi) Claiming real Tickets do not use it up. But
once an address is over the limit, every Claim from it, even with a valid code,
gets 429 until the window ends: letting valid codes through would let a guesser
keep guessing. So a guesser on a shared address also blocks the honest
Customers there for the rest of the window.

The address is Cloudflare's `CF-Connecting-IP` header only when
`Settings.behind_cloudflare` is on (the Worker sets it; Cloudflare sets the
header and overwrites any the client sent). Otherwise it is the connection's
peer address, since any client can send that header itself. Only its HMAC is
stored. Counts live in the `claim_attempts` table through the Store, so this
works on D1 with no extra service: one extra read per Claim, and two writes on
an unknown code. The check and the count are separate statements, not one
atomic step, so a burst of concurrent guesses can go slightly past `LIMIT`.
"""

from datetime import UTC, datetime, timedelta

from fastapi import Request

from readyyet.auth import iso, settings_of, token_hash
from readyyet.db import Store
from readyyet.errors import ApiError

LIMIT = 10
WINDOW = timedelta(minutes=10)


def _key(request: Request) -> str:
    settings = settings_of(request)
    address = request.headers.get("cf-connecting-ip") if settings.behind_cloudflare else None
    if not address:
        address = request.client.host if request.client else "unknown"
    return token_hash(settings, f"claim-ip:{address}")


def _window_start(now: datetime) -> str:
    seconds = int(WINDOW.total_seconds())
    epoch = int(now.timestamp()) // seconds * seconds
    return iso(datetime.fromtimestamp(epoch, UTC))


async def check(request: Request, store: Store, now: datetime) -> None:
    """Raise 429 `too_many_claims` if this client is over the limit."""
    count = await store.claim_failures(key=_key(request), window_start=_window_start(now))
    if count >= LIMIT:
        raise ApiError(
            429, "too_many_claims", "Too many Claim attempts. Please wait a few minutes and try again."
        )


async def record_failure(request: Request, store: Store, now: datetime) -> None:
    """Count an unknown Claim code against this client."""
    await store.record_claim_failure(key=_key(request), window_start=_window_start(now))
