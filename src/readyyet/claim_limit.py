"""The Claim limit: slows down guessing Claim codes.

Each client address may send at most `LIMIT` unknown Claim codes per fixed
`WINDOW`; after that every Claim from it gets 429 until the window ends. Only
unknown codes count, so Customers sharing one address (a carrier's NAT, the
Market's Wi-Fi) Claiming real Tickets are never limited.

The address is Cloudflare's `CF-Connecting-IP` header (Cloudflare sets it and
overwrites any the client sent), else the socket's peer address for a local run.
Only its HMAC is stored. Counts live in the `claim_attempts` table through the
Store, so this works on D1 with no extra service: one extra read per Claim, and
two writes on an unknown code.
"""

from datetime import UTC, datetime, timedelta

from fastapi import Request

from readyyet.auth import iso, settings_of, token_hash
from readyyet.db import Store
from readyyet.errors import ApiError

LIMIT = 10
WINDOW = timedelta(minutes=10)


def _key(request: Request) -> str:
    address = request.headers.get("cf-connecting-ip") or (
        request.client.host if request.client else "unknown"
    )
    return token_hash(settings_of(request), f"claim-ip:{address}")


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
