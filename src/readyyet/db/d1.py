"""The `Database` adapter for Cloudflare D1, used when the app runs as a Python Worker.

`binding` is the Worker's D1 binding (`env.DB`). It runs the same SQL text from
`sql.py` as the SQLite adapter, with values bound as `?` parameters. Each call
is one statement, committed on its own, as on SQLite.

What the runtime gives back (checked under `wrangler dev`): `.first()` returns a
row (dict-like) or None; `.all()` / `.run()` return an object whose `.results`
is a list of rows and whose `.meta.changes` counts changed rows. A broken
unique constraint raises a JS error whose message contains
"UNIQUE constraint failed".
"""

from contextlib import contextmanager
from typing import Any

from readyyet.db.database import Params, Row, UniqueViolation


class D1Database:
    def __init__(self, binding: Any) -> None:
        self._db = binding

    def _statement(self, sql: str, params: Params):
        statement = self._db.prepare(sql)
        return statement.bind(*params) if params else statement

    async def execute(self, sql: str, params: Params = ()) -> int:
        with _unique_violations():
            result = await self._statement(sql, params).run()
        return int(result.meta.changes)

    async def fetch_one(self, sql: str, params: Params = ()) -> Row | None:
        with _unique_violations():
            row = await self._statement(sql, params).first()
        return None if row is None else dict(row)

    async def fetch_all(self, sql: str, params: Params = ()) -> list[Row]:
        with _unique_violations():
            result = await self._statement(sql, params).all()
        return [dict(r) for r in result.results]


@contextmanager
def _unique_violations():
    try:
        yield
    except Exception as error:  # pyodide.ffi.JsException, which only exists on Workers
        if "UNIQUE constraint failed" in str(error):
            raise UniqueViolation(str(error)) from error
        raise
