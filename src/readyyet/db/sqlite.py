from pathlib import Path

import aiosqlite

from readyyet.db.database import Params, Row, unique_violations


class SqliteDatabase:
    """The `Database` adapter for a local SQLite file."""

    def __init__(self, conn: aiosqlite.Connection) -> None:
        self._conn = conn

    @classmethod
    async def open(cls, path: Path | str) -> "SqliteDatabase":
        # isolation_level=None: autocommit, one statement per transaction, like D1.
        conn = await aiosqlite.connect(path, isolation_level=None)
        conn.row_factory = aiosqlite.Row
        await conn.execute("PRAGMA foreign_keys = ON")
        await conn.execute("PRAGMA journal_mode = WAL")
        await conn.execute("PRAGMA busy_timeout = 5000")
        return cls(conn)

    async def close(self) -> None:
        await self._conn.close()

    async def execute(self, sql: str, params: Params = ()) -> int:
        with unique_violations():
            cursor = await self._conn.execute(sql, params)
        changed = cursor.rowcount
        await cursor.close()
        return changed

    async def fetch_one(self, sql: str, params: Params = ()) -> Row | None:
        with unique_violations():
            async with self._conn.execute(sql, params) as cursor:
                row = await cursor.fetchone()
        return dict(row) if row is not None else None

    async def fetch_all(self, sql: str, params: Params = ()) -> list[Row]:
        with unique_violations():
            async with self._conn.execute(sql, params) as cursor:
                rows = await cursor.fetchall()
        return [dict(r) for r in rows]
