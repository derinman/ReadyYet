"""What the Cloudflare deploy relies on that can be checked locally over HTTP.

The D1 adapter itself is checked by the manual `wrangler dev` smoke run in the
README; these tests cover the parts that run the same way under pytest.
"""

import pytest

from readyyet.db import Store

# Made with WebCrypto (Node's crypto.subtle.deriveBits, PBKDF2-SHA256, 100,000
# iterations), the backend Workers use, for the password "夜市-demo-pass".
WEBCRYPTO_HASH = (
    "pbkdf2_sha256$100000$MDEyMzQ1Njc4OWFiY2RlZg==$tadp3gK/xl/G4b4nHb9ErqtCoqlap3aYt1aRx+H5SjA="
)


@pytest.fixture
async def webcrypto_vendor(db, seeded) -> str:
    """Seeded the way conftest seeds the demo Vendors (through the Store, before
    any request): a Vendor whose password hash WebCrypto made. Returns its login."""
    await Store(db).add_vendor(
        market_id=seeded.market_id,
        display_name="雲端攤",
        login="cloud",
        password_hash=WEBCRYPTO_HASH,
        pin_x=0.5,
        pin_y=0.5,
    )
    return "cloud"


async def test_a_password_hashed_by_webcrypto_signs_in_locally(client, webcrypto_vendor):
    right = await client.post(
        "/api/vendor/sign-in", json={"login": webcrypto_vendor, "password": "夜市-demo-pass"}
    )
    wrong = await client.post(
        "/api/vendor/sign-in", json={"login": webcrypto_vendor, "password": "夜市-demo-pas"}
    )

    assert right.status_code == 200
    assert wrong.status_code == 401


async def test_the_d1_seed_file_gives_a_working_demo_market(tmp_path, settings):
    import sqlite3

    import httpx

    from readyyet.app import create_app
    from readyyet.db.sqlite import SqliteDatabase
    from readyyet.seed import seed_sql

    seed = await seed_sql(password="d1-demo-pass", iterations=1_000)
    # What `wrangler d1 execute --file` does: run the file's statements in order.
    path = tmp_path / "d1.db"
    with sqlite3.connect(path) as conn:
        conn.executescript(seed.sql)
    db = await SqliteDatabase.open(path)
    try:
        app = create_app(settings, db=db)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            vendor = seed.vendors[1]
            signed_in = await client.post(
                "/api/vendor/sign-in", json={"login": vendor.login, "password": "d1-demo-pass"}
            )
            issued = await client.post("/api/vendor/tickets")
    finally:
        await db.close()

    assert signed_in.status_code == 200
    assert signed_in.json() == {"id": vendor.id, "display_name": vendor.display_name}
    assert issued.status_code == 201
    assert issued.json()["number"] == 1


class FakeD1:
    """Stands in for a Worker's D1 binding (`env.DB`) at the system boundary:
    `prepare(sql).bind(*values)` then `await .first() / .all() / .run()`, with
    results shaped like the runtime's (rows, `.results`, `.meta.changes`) and
    errors worded like D1's. Backed by an in-memory SQLite database."""

    def __init__(self, sql: str) -> None:
        import sqlite3

        self.conn = sqlite3.connect(":memory:", isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(sql)

    def prepare(self, sql: str) -> "FakeD1Statement":
        return FakeD1Statement(self.conn, sql, ())


class FakeD1Statement:
    def __init__(self, conn, sql, values) -> None:
        self.conn, self.sql, self.values = conn, sql, values

    def bind(self, *values) -> "FakeD1Statement":
        return FakeD1Statement(self.conn, self.sql, values)

    def _run(self):
        import sqlite3
        from types import SimpleNamespace

        try:
            cursor = self.conn.execute(self.sql, self.values)
            rows = [dict(r) for r in cursor.fetchall()]
        except sqlite3.Error as error:
            raise RuntimeError(f"D1_ERROR: {error}: SQLITE_CONSTRAINT") from None
        return SimpleNamespace(
            success=True, results=rows, meta=SimpleNamespace(changes=cursor.rowcount)
        )

    async def first(self):
        rows = self._run().results
        return rows[0] if rows else None

    async def all(self):
        return self._run()

    async def run(self):
        return self._run()


async def test_on_a_worker_the_app_uses_the_d1_binding_and_worker_settings():
    from types import SimpleNamespace

    import httpx

    from readyyet.seed import seed_sql
    from readyyet.worker_app import create_worker_app

    seed = await seed_sql(password="d1-demo-pass", iterations=1_000)
    env = SimpleNamespace(
        DB=FakeD1(seed.sql), READYYET_SECRET_KEY="worker-secret", READYYET_SECURE_COOKIES="1"
    )
    app = create_worker_app()

    async def with_env(scope, receive, send):
        # What the Workers ASGI adapter does: put `env` into every request's scope.
        await app({**scope, "env": env}, receive, send)

    transport = httpx.ASGITransport(app=with_env)
    # https: the Secure cookie set below is only sent back over https.
    async with (
        httpx.AsyncClient(transport=transport, base_url="https://testserver") as vendor,
        httpx.AsyncClient(transport=transport, base_url="https://testserver") as customer,
    ):
        v = seed.vendors[0]
        signed_in = await vendor.post(
            "/api/vendor/sign-in", json={"login": v.login, "password": "d1-demo-pass"}
        )
        ticket = (await vendor.post("/api/vendor/tickets")).json()
        second = (await vendor.post("/api/vendor/tickets")).json()
        refused = await vendor.post(f"/api/vendor/tickets/{second['id']}/ready")
        await customer.post("/api/claims", json={"code": ticket["claim_url"].removeprefix("/claim/")})
        ready = await vendor.post(f"/api/vendor/tickets/{ticket['id']}/ready")
        board = await customer.get("/api/markets/1/board")  # the seed's only Market

    assert signed_in.status_code == 200
    assert "secure" in signed_in.headers["set-cookie"].lower()
    assert (ticket["number"], second["number"]) == (1, 2)
    assert refused.status_code == 409
    assert ready.json()["state"] == "ready"
    assert [(t["number"], t["state"]) for t in board.json()["tickets"]] == [(1, "ready")]
