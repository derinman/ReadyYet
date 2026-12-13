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
