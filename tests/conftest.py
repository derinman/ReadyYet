"""Shared pytest fixtures.

Every test gets a new SQLite database file, with the schema and the demo seed
applied, and an HTTP client pointed at an app that uses it. Tests talk to the
app only over HTTP and assert only on what a client can see.
"""

import secrets
from collections.abc import AsyncIterator, Iterator
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import pytest
from fastapi import FastAPI

from readyyet.app import create_app
from readyyet.config import Settings
from readyyet.db import Store
from readyyet.db.sqlite import SqliteDatabase
from readyyet.deps import get_clock
from readyyet.seed import SeedResult, seed_demo

DEMO_PASSWORD = "test-demo-password"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    static_dir = tmp_path / "static"
    static_dir.mkdir()
    (static_dir / "index.html").write_text("<!doctype html><title>ReadyYet</title>")
    return Settings(
        db_path=tmp_path / "test.db",
        static_dir=static_dir,
        secret_key="test-secret-key",
        secure_cookies=False,
    )


@pytest.fixture
async def db(settings: Settings) -> AsyncIterator[SqliteDatabase]:
    database = await SqliteDatabase.open(settings.db_path)
    try:
        yield database
    finally:
        await database.close()


@pytest.fixture
async def seeded(db: SqliteDatabase) -> SeedResult:
    """The demo Market and Vendors; `seeded.vendors[i].login/password` sign in."""
    return await seed_demo(db, password=DEMO_PASSWORD, iterations=1_000)


@pytest.fixture
def app(settings: Settings, db: SqliteDatabase, seeded: SeedResult) -> FastAPI:
    return create_app(settings, db=db)


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as c:
        yield c


class FakeClock:
    """A clock tests set by hand. Times are given as Taipei local time."""

    TAIPEI = ZoneInfo("Asia/Taipei")

    def __init__(self) -> None:
        self.moment = datetime(2026, 12, 12, 19, 0, tzinfo=self.TAIPEI)

    def now(self) -> datetime:
        return self.moment

    def set_local(self, text: str) -> None:
        """Set the time from Taipei local text, e.g. "2026-12-13 00:30"."""
        self.moment = datetime.fromisoformat(text).replace(tzinfo=self.TAIPEI)


@pytest.fixture
def clock(app: FastAPI) -> Iterator[FakeClock]:
    """Swap the app's clock for one the test controls (default 2026-12-12 19:00
    Taipei, a Market evening). Tests still talk to the app only over HTTP."""
    fake = FakeClock()
    app.dependency_overrides[get_clock] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_clock, None)


@pytest.fixture
def earlier_tickets(db: SqliteDatabase):
    """Arrange Tickets a Vendor issued earlier, in any state, on a Market day
    (default 2026-12-12, the `clock` default). Only for states no HTTP route can
    reach yet; assertions still go through HTTP."""
    store = Store(db)

    async def add(vendor_id: int, *numbers_and_states: tuple[int, str], market_day="2026-12-12"):
        for number, state in numbers_and_states:
            await store.add_ticket(
                vendor_id=vendor_id,
                market_day=market_day,
                number=number,
                claim_code_hash=secrets.token_hex(16),
                now="2026-12-12T10:00:00.000000Z",
                state=state,
            )

    return add


@pytest.fixture
async def new_client(app: FastAPI) -> AsyncIterator:
    """Make more HTTP clients on the same app, each with its own cookie jar:
    one per phone (a Vendor, a Customer, another Customer)."""
    clients: list[httpx.AsyncClient] = []

    def make() -> httpx.AsyncClient:
        c = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver")
        clients.append(c)
        return c

    yield make
    for c in clients:
        await c.aclose()
