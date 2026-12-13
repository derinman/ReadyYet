from typing import Any, Protocol, Sequence

Row = dict[str, Any]
Params = Sequence[Any]


class Database(Protocol):
    """What an adapter must provide. Values are always bound as `?` parameters.

    Each call is one statement and commits on its own (autocommit), which is how
    D1 behaves too. Use `INSERT ... RETURNING` to get new ids.
    """

    async def execute(self, sql: str, params: Params = ()) -> int:
        """Run one statement; return the number of rows changed."""
        ...

    async def fetch_one(self, sql: str, params: Params = ()) -> Row | None: ...

    async def fetch_all(self, sql: str, params: Params = ()) -> list[Row]: ...
