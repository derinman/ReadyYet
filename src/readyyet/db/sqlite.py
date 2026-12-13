from pathlib import Path

import sqlite3
from contextlib import contextmanager

import aiosqlite

from readyyet.db.database import Params, Row, UniqueViolation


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
        with _unique_violations():
            cursor = await self._conn.execute(sql, params)
        changed = cursor.rowcount
        await cursor.close()
        return changed

    async def fetch_one(self, sql: str, params: Params = ()) -> Row | None:
        with _unique_violations():
            async with self._conn.execute(sql, params) as cursor:
                row = await cursor.fetchone()
        return dict(row) if row is not None else None

    async def fetch_all(self, sql: str, params: Params = ()) -> list[Row]:
        with _unique_violations():
            async with self._conn.execute(sql, params) as cursor:
                rows = await cursor.fetchall()
        return [dict(r) for r in rows]


@contextmanager
def _unique_violations():
    try:
        yield
    except sqlite3.IntegrityError as error:
        if "UNIQUE constraint failed" in str(error):
            raise UniqueViolation(str(error)) from error
        raise
