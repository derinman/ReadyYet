"""Customer routes: Claim a Ticket, and read the Board."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Request, Response
from pydantic import BaseModel, Field

from readyyet import boards, claim_limit
from readyyet.boards import CurrentBoard
from readyyet.db import Row, Store
from readyyet.deps import Clock, get_clock, get_store
from readyyet.errors import ApiError, error_responses

router = APIRouter(prefix="/api", tags=["board"])


class ClaimIn(BaseModel):
    code: str = Field(
        min_length=1,
        max_length=128,
        description="The one-time code from the Ticket's QR URL (`/claim/<code>`). "
        "Sent in the body, never in a URL, so it stays out of logs.",
    )


class ClaimOut(BaseModel):
    market_id: int = Field(description="The Market whose Board now holds the Ticket.")
    ticket_id: int


class BoardTicket(BaseModel):
    id: int
    number: int = Field(ge=1, le=999)
    state: Literal["waiting", "ready", "collected", "cancelled"]
    vendor_id: int
    vendor_name: str = Field(description="Plain text; render it as text, never as HTML.")


class MapPin(BaseModel):
    vendor_id: int
    vendor_name: str = Field(description="Plain text; render it as text, never as HTML.")
    x: float = Field(ge=0, le=1, description="Fraction of the picture's width, from the left.")
    y: float = Field(ge=0, le=1, description="Fraction of the picture's height, from the top.")


class BoardMap(BaseModel):
    picture: str = Field(description="URL of the Organizer's picture of the Market's layout.")
    pins: list[MapPin] = Field(
        description="One pin per Vendor this Board holds a live (Waiting or Ready) Ticket "
        "from. Match a Ticket to its pin by vendor_id."
    )


class BoardOut(BaseModel):
    market_id: int
    tickets: list[BoardTicket] = Field(description="Every Ticket on this Board, newest first.")
    map: BoardMap


def _board_ticket(row: Row) -> BoardTicket:
    return BoardTicket(**row)


@router.post(
    "/claims",
    response_model=ClaimOut,
    summary="Claim a Ticket",
    description="Puts the Ticket onto this Customer's Board in its Market. The first "
    "Claim in a Market creates the Board and sets its httpOnly cookie "
    "`ry_board_<market_id>`; later Claims there use the same Board. Claiming a Ticket "
    "already on this Board succeeds and changes nothing. 404 for an unknown code; 409 "
    "`already_claimed` if another Board holds it, `ticket_closed` if it was Cancelled. 429 `too_many_claims` after "
    f"{claim_limit.LIMIT} unknown codes from one client address within "
    f"{int(claim_limit.WINDOW.total_seconds() // 60)} minutes.",
    responses=error_responses(404, 409, 429),
)
async def claim(
    body: ClaimIn,
    request: Request,
    response: Response,
    store: Annotated[Store, Depends(get_store)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> ClaimOut:
    now = clock.now()
    await claim_limit.check(request, store, now)
    try:
        claimed = await boards.claim(request, response, store, body.code, now)
    except ApiError as error:
        if error.error.code == "unknown_code":
            await claim_limit.record_failure(request, store, now)
        raise
    return ClaimOut(market_id=claimed.board.market_id, ticket_id=claimed.ticket_id)


MarketId = Annotated[int, Path(description="The Market whose Board to read.")]


@router.get(
    "/markets/{market_id}/board",
    response_model=BoardOut,
    summary="My Board",
    description="This Customer's Tickets in the Market, each with its Vendor, and the "
    "Market's Map with a pin per Vendor holding a live Ticket. Only the "
    "Board's own cookie can read it; 401 without one.",
    responses=error_responses(401),
)
async def get_board(
    market_id: MarketId, board: CurrentBoard, store: Annotated[Store, Depends(get_store)]
) -> BoardOut:
    rows = await store.board_tickets(board.id)
    market = await store.market(board.market_id)
    pins = await store.board_pins(board.id)
    return BoardOut(
        market_id=board.market_id,
        tickets=[_board_ticket(r) for r in rows],
        map=BoardMap(picture=market["map_picture"], pins=[MapPin(**p) for p in pins]),
    )


@router.get(
    "/markets/{market_id}/board/tickets/{ticket_id}",
    response_model=BoardTicket,
    summary="One Ticket on my Board",
    description="404 for any Ticket not on this Board, whether or not it exists, so the "
    "answer reveals nothing about other Customers' Tickets.",
    responses=error_responses(401, 404),
)
async def get_board_ticket(
    market_id: MarketId,
    ticket_id: int,
    board: CurrentBoard,
    store: Annotated[Store, Depends(get_store)],
) -> BoardTicket:
    row = await store.board_ticket(board_id=board.id, ticket_id=ticket_id)
    if row is None:
        raise ApiError(404, "ticket_not_found", "No such Ticket on this Board.")
    return _board_ticket(row)
