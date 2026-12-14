from readyyet.db import sql
from readyyet.db.database import Database, Row


class Store:
    """The operations the API needs, each built from statements in `sql.py`."""

    def __init__(self, db: Database) -> None:
        self.db = db

    async def reset_schema(self) -> None:
        """Drop every table and create them again, empty."""
        for statement in sql.DROP_TABLES + sql.CREATE_TABLES:
            await self.db.execute(statement)

    async def create_schema(self) -> None:
        for statement in sql.CREATE_TABLES:
            await self.db.execute(statement)

    async def ping(self) -> bool:
        row = await self.db.fetch_one(sql.PING)
        return row is not None and row["ok"] == 1

    async def add_market(
        self, *, name: str, map_picture: str, time_zone: str, rollover_time: str
    ) -> int:
        row = await self.db.fetch_one(
            sql.INSERT_MARKET, (name, map_picture, time_zone, rollover_time)
        )
        assert row is not None
        return row["id"]

    async def add_vendor(
        self,
        *,
        market_id: int,
        display_name: str,
        login: str,
        password_hash: str,
        pin_x: float,
        pin_y: float,
    ) -> int:
        row = await self.db.fetch_one(
            sql.INSERT_VENDOR,
            (market_id, display_name, login, password_hash, pin_x, pin_y),
        )
        assert row is not None
        return row["id"]

    async def add_vendor_or_reset_password(
        self,
        *,
        market_name: str,
        display_name: str,
        login: str,
        password_hash: str,
        pin_x: float,
        pin_y: float,
    ) -> None:
        """Add the Vendor to the Market named `market_name`; if `login` is taken,
        change only that Vendor's password hash."""
        await self.db.execute(
            sql.UPSERT_VENDOR_PASSWORD,
            (display_name, login, password_hash, pin_x, pin_y, market_name),
        )

    async def vendor_by_login(self, login: str) -> Row | None:
        """id, market_id, display_name and password_hash, or None."""
        return await self.db.fetch_one(sql.SELECT_VENDOR_BY_LOGIN, (login,))

    async def add_vendor_session(
        self, *, token_hash: str, vendor_id: int, expires_at: str
    ) -> None:
        await self.db.execute(sql.INSERT_VENDOR_SESSION, (token_hash, vendor_id, expires_at))

    async def session_vendor(self, *, token_hash: str, now: str) -> Row | None:
        """id, market_id and display_name of the session's Vendor, if it is live."""
        return await self.db.fetch_one(sql.SELECT_SESSION_VENDOR, (token_hash, now))

    async def delete_vendor_session(self, token_hash: str) -> None:
        await self.db.execute(sql.DELETE_VENDOR_SESSION, (token_hash,))

    async def market(self, market_id: int) -> Row | None:
        return await self.db.fetch_one(sql.SELECT_MARKET, (market_id,))

    async def live_numbers(self, *, vendor_id: int, market_day: str) -> set[int]:
        rows = await self.db.fetch_all(sql.SELECT_LIVE_NUMBERS, (vendor_id, market_day))
        return {r["number"] for r in rows}

    async def last_number(self, *, vendor_id: int, market_day: str) -> int | None:
        row = await self.db.fetch_one(sql.SELECT_LAST_NUMBER, (vendor_id, market_day))
        return None if row is None else row["number"]

    async def add_ticket(
        self,
        *,
        vendor_id: int,
        market_day: str,
        number: int,
        claim_code_hash: str,
        now: str,
        state: str = "waiting",
    ) -> Row:
        """Insert a Ticket; raises UniqueViolation if `number` is already live.
        Returns id, number, state, board_id and created_at."""
        row = await self.db.fetch_one(
            sql.INSERT_TICKET,
            (vendor_id, market_day, number, state, claim_code_hash, now, now),
        )
        assert row is not None
        return row

    async def vendor_tickets(
        self, *, vendor_id: int, market_day: str, states: tuple[str, str]
    ) -> list[Row]:
        """This Vendor's Tickets on the Market day in either of `states`, newest first."""
        return await self.db.fetch_all(
            sql.SELECT_VENDOR_TICKETS, (vendor_id, market_day, *states)
        )

    async def ticket_by_claim_code(self, claim_code_hash: str) -> Row | None:
        """id, state, board_id and market_id of the Ticket with this Claim code."""
        return await self.db.fetch_one(sql.SELECT_TICKET_BY_CLAIM_CODE, (claim_code_hash,))

    async def add_board(self, *, market_id: int, token_hash: str, now: str) -> int:
        row = await self.db.fetch_one(sql.INSERT_BOARD, (market_id, token_hash, now))
        assert row is not None
        return row["id"]

    async def board_id(self, *, token_hash: str, market_id: int) -> int | None:
        row = await self.db.fetch_one(sql.SELECT_BOARD, (token_hash, market_id))
        return None if row is None else row["id"]

    async def claim_ticket(self, *, ticket_id: int, board_id: int, now: str) -> bool:
        """Put an unclaimed Waiting Ticket on the Board. False if it was not
        (already Claimed, possibly by a racing request, or no longer Waiting)."""
        return await self.db.execute(sql.CLAIM_TICKET, (board_id, now, ticket_id)) == 1

    async def board_tickets(self, board_id: int) -> list[Row]:
        """id, number, state, vendor_id and vendor_name of each Ticket on the Board."""
        return await self.db.fetch_all(sql.SELECT_BOARD_TICKETS, (board_id,))

    async def board_pins(self, board_id: int) -> list[Row]:
        """vendor_id, vendor_name and pin x, y of each Vendor on the Board's Map."""
        return await self.db.fetch_all(sql.SELECT_BOARD_PINS, (board_id,))

    async def board_ticket(self, *, board_id: int, ticket_id: int) -> Row | None:
        return await self.db.fetch_one(sql.SELECT_BOARD_TICKET, (board_id, ticket_id))

    async def ticket(self, ticket_id: int) -> Row | None:
        """id, vendor_id, number, state, board_id and created_at of a Ticket, or None."""
        return await self.db.fetch_one(sql.SELECT_TICKET, (ticket_id,))

    async def move_ticket(
        self,
        *,
        ticket_id: int,
        vendor_id: int,
        current: str,
        target: str,
        needs_claim: bool,
        now: str,
    ) -> Row | None:
        """Move the Vendor's Ticket from `current` to `target` in one conditional
        update. None if it was not in `current` state (or not Claimed when
        `needs_claim`) at that moment. Returns id, number, state, board_id, created_at."""
        return await self.db.fetch_one(
            sql.MOVE_TICKET,
            (target, now, ticket_id, vendor_id, current, int(needs_claim)),
        )

    async def failed_attempts(self, *, key: str, window_start: str) -> int:
        """Failed attempts counted for this key in this window."""
        row = await self.db.fetch_one(sql.SELECT_FAILED_ATTEMPTS, (key, window_start))
        return 0 if row is None else row["count"]

    async def record_failed_attempt(self, *, key: str, window_start: str) -> None:
        """Count one failed attempt, and drop counts of earlier windows."""
        await self.db.execute(sql.RECORD_FAILED_ATTEMPT, (key, window_start))
        await self.db.execute(sql.DELETE_OLD_FAILED_ATTEMPTS, (window_start,))
