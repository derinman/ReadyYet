from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, Protocol, Sequence

Row = dict[str, Any]
Params = Sequence[Any]


class UniqueViolation(Exception):
    """A statement broke a UNIQUE constraint or unique index. Adapters raise
    this instead of their driver's error (sqlite3.IntegrityError, D1's
    "UNIQUE constraint failed" JsException), so callers can retry.
    The message is the driver's, which names the columns."""


@contextmanager
def unique_violations() -> Iterator[None]:
    """Turn a driver's unique-constraint error into `UniqueViolation`. SQLite
    (sqlite3.IntegrityError) and D1 (a JsException, which only exists on
    Workers) both word it "UNIQUE constraint failed"."""
    try:
        yield
    except Exception as error:
        if "UNIQUE constraint failed" in str(error):
            raise UniqueViolation(str(error)) from error
        raise


class Database(Protocol):
    """What an adapter must provide. Values are always bound as `?` parameters.

    Each call is one statement and commits on its own (autocommit), which is how
    D1 behaves too. Use `INSERT ... RETURNING` to get new ids.
    """

    async def execute(self, sql: str, params: Params = ()) -> int:
        """Run one statement; return the number of rows changed.
        Every method raises `UniqueViolation` on a unique-constraint failure."""
        ...

    async def fetch_one(self, sql: str, params: Params = ()) -> Row | None: ...

    async def fetch_all(self, sql: str, params: Params = ()) -> list[Row]: ...
