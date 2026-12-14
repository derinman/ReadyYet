# Plain parameterized SQL on SQLite and D1, no ORM

ReadyYet stores its data in SQL: SQLite when run locally and Cloudflare D1 when deployed. Both speak the same SQLite dialect, so the back end talks to them through one small data-access layer that runs plain parameterized SQL. No ORM is used.

The rules that matter most are relational and concurrent: a Vendor never hands out a number already in use, a Ticket moves only along allowed states, and only its own Vendor moves it. SQL enforces these in the database itself, with a partial unique index over a Vendor's Waiting and Ready Tickets (numbers start again after 999, so only live Tickets must differ) and with conditional updates (`UPDATE … WHERE id = ? AND vendor_id = ? AND state = 'waiting'`) that check owner, state and move in one atomic step. A document store such as MongoDB could do this too, but would put the rules in application code and need a second hosted service, since Cloudflare offers no document database.

An ORM (SQLAlchemy, SQLModel) was rejected because neither runs on D1, so it would rule out the Cloudflare deployment. Plain SQL also makes the injection defence plain to see: every value is bound as a parameter, never formatted into the query text.

## Consequences

- Queries are written by hand, so the data-access layer carries the tests for each one.
- Moving to an ORM later means rewriting the data-access layer, not the rules above it.

## Exception: the generated D1 seed files (2026-12-13, amended 2026-12-14)

D1 has no driver outside a Worker, so the demo seed reaches D1 as a SQL file run by `wrangler d1 execute --file`: `uv run seed-d1` writes the whole seed, and `uv run seed-reviewer` prints the SQL that adds the reviewer Vendor or resets its password. `db/sql_file.py` produces that file by recording the same parameterized statements the seed runs on SQLite and writing each value into the text as a SQL literal (`_literal`: strings quoted with `'` doubled, numbers, NULL; any other type is refused). This is the only place values are formatted into SQL. It is acceptable because the input is trusted and offline: only the seed's own constants and the hashes it computes (for `seed-reviewer`, the hash of the password in `READYYET_REVIEWER_PASSWORD`), never anything from a request, and the files are generated on a developer's machine. The app itself, on SQLite and on D1, still binds every value as a parameter.
