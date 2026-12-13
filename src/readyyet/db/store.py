from readyyet.db import sql
from readyyet.db.database import Database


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
