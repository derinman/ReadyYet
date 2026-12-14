"""Shared pytest fixtures.

Every test gets a new SQLite database file, with the schema and the demo seed
applied, and an HTTP client pointed at an app that uses it. Tests talk to the
app only over HTTP and assert only on what a client can see.
"""

from collections.abc import AsyncIterator, Callable, Iterator
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import pytest
from fastapi import FastAPI

from readyyet.app import create_app
from readyyet.config import Settings
from readyyet.db.sqlite import SqliteDatabase
from readyyet.deps import get_clock
from readyyet.seed import SeedResult, seed_demo

DEMO_PASSWORD = "test-demo-password"


@pytest.fixture
def settings(request: pytest.FixtureRequest, tmp_path: Path) -> Settings:
    """Local settings. A test marked `@pytest.mark.behind_cloudflare` gets the
    app as the Worker runs it, trusting Cloudflare's `CF-Connecting-IP`."""
    static_dir = tmp_path / "static"
    static_dir.mkdir()
    (static_dir / "index.html").write_text("<!doctype html><title>ReadyYet</title>")
    return Settings(
        db_path=tmp_path / "test.db",
        static_dir=static_dir,
        secret_key="test-secret-key",
        secure_cookies=False,
        behind_cloudflare=request.node.get_closest_marker("behind_cloudflare") is not None,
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
async def new_client(app: FastAPI) -> AsyncIterator:
    """Make more HTTP clients on the same app, each with its own cookie jar:
    one per phone (a Vendor, a Customer, another Customer). `address` is the
    phone's network address as the app's connection sees it."""
    clients: list[httpx.AsyncClient] = []

    def make(address: str = "127.0.0.1") -> httpx.AsyncClient:
        transport = httpx.ASGITransport(app=app, client=(address, 123))
        c = httpx.AsyncClient(transport=transport, base_url="http://testserver")
        clients.append(c)
        return c

    yield make
    for c in clients:
        await c.aclose()


@pytest.fixture
async def phones(settings) -> AsyncIterator[Callable[[], httpx.AsyncClient]]:
    """Make HTTP clients (one per phone, each with its own cookies) on an app
    that opens the seeded database at its first use."""
    state: dict = {}
    clients: list[httpx.AsyncClient] = []

    async def app(scope, receive, send):
        if "app" not in state:
            state["db"] = await SqliteDatabase.open(settings.db_path)
            state["app"] = create_app(settings, db=state["db"])
        await state["app"](scope, receive, send)

    def make() -> httpx.AsyncClient:
        c = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver")
        clients.append(c)
        return c

    yield make
    for c in clients:
        await c.aclose()
    if "db" in state:
        await state["db"].close()


async def sign_in(phone, login, password) -> httpx.Response:
    """Sign a Vendor in on this phone."""
    return await phone.post("/api/vendor/sign-in", json={"login": login, "password": password})


async def claim(customer, ticket) -> None:
    """Claim the issued Ticket on the Customer's phone, as scanning its QR code does."""
    code = ticket["claim_url"].removeprefix("/claim/")
    assert (await customer.post("/api/claims", json={"code": code})).status_code == 200
