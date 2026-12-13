"""Data-access layer (ADR 0001): plain parameterized SQL, no ORM.

- `sql.py` holds every SQL statement, so every adapter runs the same text.
- `Database` is the async interface an adapter implements: `sqlite.py` locally,
  `d1.py` on Cloudflare Workers, `sql_file.py` to write the seed as SQL for D1.
- `Store` turns statements into the operations the API needs. Routers use the
  Store, never SQL.
"""

from readyyet.db.database import Database, Row, UniqueViolation
from readyyet.db.store import Store

__all__ = ["Database", "Row", "Store", "UniqueViolation"]
