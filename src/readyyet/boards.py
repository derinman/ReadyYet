"""Boards: the Claim, Board tokens and their cookie, and the current-Board dependency.

A Board token is random (256 bits) and lives only in an httpOnly, SameSite=Lax
cookie, one per Market (`ry_board_<market_id>`), so a Customer at two Markets has
two Boards. The database stores only its HMAC (`auth.token_hash`), as for
Vendor sessions and Claim codes.
"""

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Annotated

from fastapi import Depends, Path, Request, Response

from readyyet.auth import iso, settings_of, token_hash
from readyyet.db import Store
from readyyet.deps import get_store
from readyyet.errors import ApiError

# A Market day, including a night market past midnight; the next visit starts a new Board.
COOKIE_LIFETIME = timedelta(hours=24)


def cookie_name(market_id: int) -> str:
    return f"ry_board_{market_id}"


@dataclass(frozen=True)
class Board:
    id: int
    market_id: int


async def _board_from_cookie(request: Request, store: Store, market_id: int) -> int | None:
    token = request.cookies.get(cookie_name(market_id))
    if not token:
        return None
    return await store.board_id(
        token_hash=token_hash(settings_of(request), token), market_id=market_id
    )


async def current_board(
    request: Request,
    store: Annotated[Store, Depends(get_store)],
    market_id: Annotated[int, Path(description="The Market whose Board to read.")],
) -> Board:
    """Dependency for Board routes under /api/markets/{market_id}/board: this
    Customer's Board in that Market, or 401. Sets `request.state.actor`."""
    board_id = await _board_from_cookie(request, store, market_id)
    if board_id is None:
        raise ApiError(401, "no_board", "No Board here yet. Scan a Ticket's QR code first.")
    request.state.actor = f"board:{board_id}"
    return Board(id=board_id, market_id=market_id)


CurrentBoard = Annotated[Board, Depends(current_board)]


@dataclass(frozen=True)
class Claimed:
    board: Board
    ticket_id: int


async def claim(
    request: Request, response: Response, store: Store, code: str, now: datetime
) -> Claimed:
    """Claim the Ticket with this code onto the Customer's Board in its Market,
    creating the Board (and setting its cookie) on the first Claim there.

    404 `unknown_code`; 409 `already_claimed` if another Board holds it; 409
    `ticket_closed` if it was Cancelled before anyone Claimed it. A Ticket
    already on this Board succeeds and changes nothing.
    """
    settings = settings_of(request)
    ticket = await store.ticket_by_claim_code(token_hash(settings, code))
    if ticket is None:
        raise ApiError(404, "unknown_code", "This QR code is not a ReadyYet Ticket.")
    market_id = ticket["market_id"]
    board_id = await _board_from_cookie(request, store, market_id)

    if ticket["board_id"] is None:
        if board_id is None:
            token = secrets.token_urlsafe(32)
            board_id = await store.add_board(
                market_id=market_id, token_hash=token_hash(settings, token), now=iso(now)
            )
            _set_cookie(request, response, market_id, token)
        if await store.claim_ticket(ticket_id=ticket["id"], board_id=board_id, now=iso(now)):
            request.state.actor = f"board:{board_id}"
            return Claimed(Board(id=board_id, market_id=market_id), ticket["id"])
        # Lost a race, or the Ticket is no longer Waiting: read it again. On an
        # error the cookie is not sent, so a Board made here stays empty and unused.
        ticket = await store.ticket_by_claim_code(token_hash(settings, code))
        assert ticket is not None

    if ticket["board_id"] is None:
        raise ApiError(409, "ticket_closed", "This Ticket was cancelled. Please ask the Vendor.")
    if ticket["board_id"] != board_id:
        raise ApiError(409, "already_claimed", "Someone already Claimed this Ticket. Please ask the Vendor.")
    request.state.actor = f"board:{board_id}"
    return Claimed(Board(id=board_id, market_id=market_id), ticket["id"])


def _set_cookie(request: Request, response: Response, market_id: int, token: str) -> None:
    response.set_cookie(
        cookie_name(market_id),
        token,
        max_age=int(COOKIE_LIFETIME.total_seconds()),
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings_of(request).secure_cookies,
    )

