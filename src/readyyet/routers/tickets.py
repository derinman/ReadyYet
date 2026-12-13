"""The signed-in Vendor's Tickets: issue one, and list today's live ones."""

import secrets
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, Request
from pydantic import BaseModel, Field

from readyyet import ticket_rules
from readyyet.auth import CurrentVendor, Vendor, iso, settings_of, token_hash
from readyyet.db import Row, Store, UniqueViolation
from readyyet.deps import Clock, get_clock, get_store
from readyyet.errors import ApiError, error_responses

router = APIRouter(prefix="/api/vendor/tickets", tags=["tickets"])

# Each round of a race lets at least one request win, so this bounds the
# retries of any realistic burst; past it the request fails safely with 503.
MAX_ATTEMPTS = 50


class TicketOut(BaseModel):
    id: int
    number: int = Field(ge=1, le=999)
    state: Literal["waiting", "ready", "collected", "cancelled"]
    claimed: bool = Field(description="Whether a Customer has Claimed it onto a Board.")
    created_at: str = Field(description="UTC, ISO-8601.")


class IssuedTicket(TicketOut):
    claim_url: str = Field(
        description="Path of the one-time Claim URL (`/claim/<code>`), relative to this "
        "site. The front end prefixes its own origin and renders it as a QR code. "
        "Shown only here, once: the server keeps only a hash of the code.",
        examples=["/claim/3q2-7wEXAMPLEexampleEXAMPLEexampleEXAMPLE0"],
    )


def _ticket_out(row: Row) -> TicketOut:
    return TicketOut(
        id=row["id"],
        number=row["number"],
        state=row["state"],
        claimed=row["board_id"] is not None,
        created_at=row["created_at"],
    )


async def _market_day(store: Store, vendor: Vendor, moment: datetime) -> str:
    market = await store.market(vendor.market_id)
    assert market is not None
    return ticket_rules.market_day(
        moment, market["time_zone"], market["rollover_time"]
    ).isoformat()


@router.post(
    "",
    status_code=201,
    response_model=IssuedTicket,
    summary="Issue a Ticket",
    description="Gives the next number for this Vendor on today's Market day: counting "
    "up from 1, starting again at 1 after 999, skipping numbers still Waiting or Ready. "
    "Concurrent requests always get different numbers. 409 when all 999 are live.",
    responses=error_responses(401, 409, 503),
)
async def issue_ticket(
    request: Request,
    vendor: CurrentVendor,
    store: Annotated[Store, Depends(get_store)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> IssuedTicket:
    now = clock.now()
    day = await _market_day(store, vendor, now)
    code = secrets.token_urlsafe(32)
    code_hash = token_hash(settings_of(request), code)
    for _ in range(MAX_ATTEMPTS):
        number = ticket_rules.next_number(
            await store.live_numbers(vendor_id=vendor.id, market_day=day),
            await store.last_number(vendor_id=vendor.id, market_day=day),
        )
        if number is None:
            raise ApiError(
                409, "numbers_exhausted", "All 999 numbers are in use. Finish or cancel some Tickets first."
            )
        try:
            row = await store.add_ticket(
                vendor_id=vendor.id,
                market_day=day,
                number=number,
                claim_code_hash=code_hash,
                now=iso(now),
            )
        except UniqueViolation:
            continue  # another request took this number first: pick the next one
        return IssuedTicket(**_ticket_out(row).model_dump(), claim_url=f"/claim/{code}")
    raise ApiError(503, "busy", "Too many Tickets at once. Please try again.")


@router.get(
    "",
    response_model=list[TicketOut],
    summary="List my live Tickets",
    description="This Vendor's Waiting and Ready Tickets for today's Market day, newest "
    "first, each saying whether it has been Claimed. Filter with `state`.",
    responses=error_responses(401),
)
async def list_tickets(
    vendor: CurrentVendor,
    store: Annotated[Store, Depends(get_store)],
    clock: Annotated[Clock, Depends(get_clock)],
    state: Annotated[
        Literal["waiting", "ready"] | None, Query(description="Only this state.")
    ] = None,
) -> list[TicketOut]:
    day = await _market_day(store, vendor, clock.now())
    states = (state, state) if state else ticket_rules.LIVE_STATES
    rows = await store.vendor_tickets(vendor_id=vendor.id, market_day=day, states=states)
    return [_ticket_out(r) for r in rows]


TicketId = Annotated[int, Path(description="The Ticket's id.")]

_REFUSED = {
    ticket_rules.READY: "Only a Waiting Ticket that a Customer has Claimed can be marked Ready.",
    ticket_rules.COLLECTED: "Only a Ready Ticket can be marked Collected.",
    ticket_rules.CANCELLED: "Only a Waiting or Ready Ticket can be Cancelled.",
}


async def _own_ticket(store: Store, vendor: Vendor, ticket_id: int) -> Row:
    """The Ticket if it is this Vendor's: 404 if unknown, 403 if another Vendor's."""
    row = await store.ticket(ticket_id)
    if row is None:
        raise ApiError(404, "ticket_not_found", "No such Ticket.")
    if row["vendor_id"] != vendor.id:
        raise ApiError(403, "not_your_ticket", "This Ticket belongs to another Vendor.")
    return row


@router.get(
    "/{ticket_id}",
    response_model=TicketOut,
    summary="One of my Tickets",
    description="Any state, any day. 403 for another Vendor's Ticket, 404 for an unknown one.",
    responses=error_responses(401, 403, 404),
)
async def get_ticket(
    ticket_id: TicketId, vendor: CurrentVendor, store: Annotated[Store, Depends(get_store)]
) -> TicketOut:
    return _ticket_out(await _own_ticket(store, vendor, ticket_id))


async def _move(
    store: Store, vendor: Vendor, ticket_id: int, target: str, now: datetime
) -> TicketOut:
    ticket = await _own_ticket(store, vendor, ticket_id)
    current, claimed = ticket["state"], ticket["board_id"] is not None
    if ticket_rules.can_move(current, target, claimed=claimed):
        row = await store.move_ticket(
            ticket_id=ticket_id,
            vendor_id=vendor.id,
            current=current,
            target=target,
            needs_claim=ticket_rules.MOVES[(current, target)],
            now=iso(now),
        )
        if row is not None:
            return _ticket_out(row)
        # Another request moved it between our read and our update.
    raise ApiError(409, "move_not_allowed", _REFUSED[target])


def _move_route(target: str, summary: str, description: str):
    async def move(
        ticket_id: TicketId,
        vendor: CurrentVendor,
        store: Annotated[Store, Depends(get_store)],
        clock: Annotated[Clock, Depends(get_clock)],
    ) -> TicketOut:
        return await _move(store, vendor, ticket_id, target, clock.now())

    move.__name__ = f"mark_{target}"
    router.add_api_route(
        f"/{{ticket_id}}/{target}",
        move,
        methods=["POST"],
        response_model=TicketOut,
        summary=summary,
        description=description
        + " Returns the updated Ticket. 409 `move_not_allowed` for any other move "
        "(the Ticket is left unchanged), 403 for another Vendor's Ticket, 404 for an "
        "unknown one.",
        responses=error_responses(401, 403, 404, 409),
    )


_move_route(
    ticket_rules.READY,
    "Mark a Ticket Ready",
    "Waiting -> Ready, only once a Customer has Claimed it; their Board shows it Ready.",
)
_move_route(ticket_rules.COLLECTED, "Mark a Ticket Collected", "Ready -> Collected.")
_move_route(ticket_rules.CANCELLED, "Cancel a Ticket", "Waiting or Ready -> Cancelled.")
