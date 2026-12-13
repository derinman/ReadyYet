"""A `Database` adapter that writes statements to a SQL file instead of running them.

D1 has no driver outside a Worker, so the seed reaches D1 as a file:
`wrangler d1 execute <db> --file seed.sql`. This adapter records the very
statements `seed_demo` runs on SQLite, with each bound value written in as a SQL
literal by `_literal` (the file is never fed untrusted input: only the seed's own
constants and the hashes it makes). This is the one exception to ADR 0001's
"values are always bound as parameters"; see the Exception note in
docs/adr/0001-plain-parameterized-sql-on-sqlite-and-d1.md.

It only suits a run on freshly reset tables: `INSERT ... RETURNING id` is
answered with 1, 2, 3, ... per table, which is what SQLite assigns to new rows
of an empty table.
"""

import re
from collections import Counter

from readyyet.db.database import Params, Row

_INSERT_INTO = re.compile(r"^\s*INSERT\s+INTO\s+(\w+)", re.IGNORECASE)


class SqlFileDatabase:
    def __init__(self) -> None:
        self.statements: list[str] = []
        self._ids: Counter[str] = Counter()

    @property
    def sql(self) -> str:
        return "".join(f"{s};\n" for s in self.statements)

    async def execute(self, sql: str, params: Params = ()) -> int:
        self._record(sql, params)
        return 1

    async def fetch_one(self, sql: str, params: Params = ()) -> Row | None:
        self._record(sql, params)
        insert = _INSERT_INTO.match(sql)
        if insert is None or "RETURNING id" not in sql:
            raise NotImplementedError("SqlFileDatabase only answers INSERT ... RETURNING id")
        table = insert.group(1)
        self._ids[table] += 1
        return {"id": self._ids[table]}

    async def fetch_all(self, sql: str, params: Params = ()) -> list[Row]:
        raise NotImplementedError("SqlFileDatabase cannot read")

    def _record(self, sql: str, params: Params) -> None:
        pieces = " ".join(sql.split()).split("?")
        if len(pieces) != len(params) + 1:
            raise ValueError("placeholder count does not match the parameters")
        text = pieces[0]
        for value, piece in zip(params, pieces[1:]):
            text += _literal(value) + piece
        self.statements.append(text)


def _literal(value: object) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return str(int(value))
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        return "'" + value.replace("'", "''") + "'"
    raise TypeError(f"cannot write {type(value).__name__} as a SQL literal")
