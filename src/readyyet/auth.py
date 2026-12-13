"""Vendor sessions: sign-in, the session cookie, and the current-Vendor dependency.

The session token is random (256 bits) and lives only in an httpOnly,
SameSite=Lax cookie. The database stores only an HMAC-SHA256 of it, keyed with
the configured secret, so a leaked table cannot be replayed as cookies.
Secure comes from `Settings.secure_cookies` (env), not from the request scheme:
`wrangler dev` reports http even when the deployed site is https.
"""

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, Request, Response

from readyyet.config import Settings
from readyyet.db import Store
from readyyet.deps import get_store
from readyyet.errors import ApiError
from readyyet.passwords import hash_password, verify_password

COOKIE_NAME = "ry_vendor_session"
# Long enough for a whole Market day, including a night market past midnight.
SESSION_LIFETIME = timedelta(hours=24)


def settings_of(request: Request) -> Settings:
    return request.app.state.settings


def token_hash(settings: Settings, token: str) -> str:
    """HMAC-SHA256 of a secret token (session, Claim code, Board token), keyed
    with the configured secret: what the database stores instead of the token."""
    return hmac.new(settings.secret_key.encode(), token.encode(), hashlib.sha256).hexdigest()


def _now() -> datetime:
    return datetime.now(UTC)


def iso(moment: datetime) -> str:
    """UTC text of one fixed format, so text comparison orders times."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


@dataclass(frozen=True)
class Vendor:
    """The signed-in Vendor, as Vendor routes see it."""

    id: int
    market_id: int
    display_name: str


def _not_signed_in() -> ApiError:
    return ApiError(401, "not_signed_in", "Sign in as a Vendor first.")


async def current_vendor(
    request: Request, store: Annotated[Store, Depends(get_store)]
) -> Vendor:
    """Dependency for every Vendor route: the session's Vendor, or 401.
    Also sets `request.state.actor` so the request log names the Vendor."""
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise _not_signed_in()
    row = await store.session_vendor(
        token_hash=token_hash(settings_of(request), token), now=iso(_now())
    )
    if row is None:
        raise _not_signed_in()
    request.state.actor = f"vendor:{row['id']}"
    return Vendor(id=row["id"], market_id=row["market_id"], display_name=row["display_name"])


CurrentVendor = Annotated[Vendor, Depends(current_vendor)]


async def authenticate(store: Store, login: str, password: str):
    """The Vendor row if login and password match, else None. An unknown login
    still runs one password check, so both failures take about the same time."""
    vendor = await store.vendor_by_login(login)
    if vendor is None:
        await verify_password(password, await _dummy_hash())
        return None
    if not await verify_password(password, vendor["password_hash"]):
        return None
    return vendor


_DUMMY_HASH: str | None = None


async def _dummy_hash() -> str:
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = await hash_password(secrets.token_urlsafe(16))
    return _DUMMY_HASH


async def start_session(
    request: Request, response: Response, store: Store, vendor_id: int
) -> None:
    settings = settings_of(request)
    token = secrets.token_urlsafe(32)
    expires = _now() + SESSION_LIFETIME
    await store.add_vendor_session(
        token_hash=token_hash(settings, token),
        vendor_id=vendor_id,
        expires_at=iso(expires),
    )
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.secure_cookies,
    )


async def end_session(request: Request, response: Response, store: Store) -> None:
    """Delete the session (if any) and clear the cookie. Safe to call twice."""
    settings = settings_of(request)
    token = request.cookies.get(COOKIE_NAME)
    if token:
        await store.delete_vendor_session(token_hash(settings, token))
    response.delete_cookie(
        COOKIE_NAME, path="/", httponly=True, samesite="lax", secure=settings.secure_cookies
    )
