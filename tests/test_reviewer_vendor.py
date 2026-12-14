"""The reviewer Vendor 「評審試用攤」: a sixth Vendor in the demo seed, for hiring
reviewers to try the core flow without touching the demo Vendors.

Each test seeds a fresh database the way the author does, through `uv run seed`
or `uv run seed-d1` (the D1 SQL file is run the way `wrangler d1 execute --file`
runs it), then talks to the app over HTTP. Tests check only what a client sees:
the seed command's printed output, status codes, response bodies.
"""

import asyncio
import logging
import sqlite3
from collections.abc import AsyncIterator, Awaitable, Callable

import httpx
import pytest

from readyyet import cli
from readyyet.app import create_app
from readyyet.db.sqlite import SqliteDatabase

REVIEWER_LOGIN = "reviewer"
REVIEWER_NAME = "評審試用攤"
REVIEWER_PASSWORD = "test-reviewer-pass"
DEMO_PASSWORD = "test-demo-pass"


# The commands call asyncio.run, so they run in a thread, off the test's loop.


async def seed_locally(monkeypatch, capsys, settings, tmp_path) -> str:
    """Run `uv run seed` into the test's database; return what it printed."""
    monkeypatch.setenv("READYYET_DB_PATH", str(settings.db_path))
    await asyncio.to_thread(cli.seed)
    return capsys.readouterr().out


async def seed_d1(monkeypatch, capsys, settings, tmp_path) -> str:
    """Run `uv run seed-d1 <file>`, then the file's statements against the test's
    database, as `wrangler d1 execute --file` does; return what the command printed."""
    sql_path = tmp_path / "seed-d1.sql"
    monkeypatch.setattr("sys.argv", ["seed-d1", str(sql_path)])
    await asyncio.to_thread(cli.seed_d1)
    out = capsys.readouterr().out
    with sqlite3.connect(settings.db_path) as conn:
        conn.executescript(sql_path.read_text(encoding="utf-8"))
    return out


SEEDS = {"local": seed_locally, "d1": seed_d1}


@pytest.fixture(params=SEEDS)
def seed(request, monkeypatch, capsys, settings, tmp_path) -> Callable[..., Awaitable[str]]:
    """Seeds a fresh database through one of the two seed commands, with the
    given environment variables set (and the others unset)."""

    async def run(**env: str) -> str:
        for name in ("READYYET_DEMO_PASSWORD", "READYYET_REVIEWER_PASSWORD"):
            monkeypatch.delenv(name, raising=False)
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        return await SEEDS[request.param](monkeypatch, capsys, settings, tmp_path)

    return run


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
    return await phone.post("/api/vendor/sign-in", json={"login": login, "password": password})


async def test_the_reviewer_vendor_signs_in_with_the_configured_password(seed, phones):
    await seed(READYYET_DEMO_PASSWORD=DEMO_PASSWORD, READYYET_REVIEWER_PASSWORD=REVIEWER_PASSWORD)

    signed_in = await sign_in(phones(), REVIEWER_LOGIN, REVIEWER_PASSWORD)

    assert signed_in.status_code == 200
    assert signed_in.json()["display_name"] == REVIEWER_NAME


async def claim(customer, ticket) -> None:
    code = ticket["claim_url"].removeprefix("/claim/")
    assert (await customer.post("/api/claims", json={"code": code})).status_code == 200


async def test_the_reviewer_vendor_moves_its_own_ticket_and_the_board_shows_its_pin(
    seed, phones
):
    await seed(READYYET_REVIEWER_PASSWORD=REVIEWER_PASSWORD)
    reviewer, customer = phones(), phones()
    me = (await sign_in(reviewer, REVIEWER_LOGIN, REVIEWER_PASSWORD)).json()

    ticket = (await reviewer.post("/api/vendor/tickets")).json()
    await claim(customer, ticket)
    board = (await customer.get("/api/markets/1/board")).json()  # the seed's only Market
    ready = await reviewer.post(f"/api/vendor/tickets/{ticket['id']}/ready")
    collected = await reviewer.post(f"/api/vendor/tickets/{ticket['id']}/collected")

    assert (ticket["number"], ticket["state"]) == (1, "waiting")
    assert board["map"]["pins"] == [
        {"vendor_id": me["id"], "vendor_name": REVIEWER_NAME, "x": 0.85, "y": 0.70}
    ]
    assert ready.status_code == 200
    assert ready.json()["state"] == "ready"
    assert collected.status_code == 200
    assert collected.json()["state"] == "collected"


async def test_the_reviewer_vendor_moving_a_demo_vendors_ticket_gets_403(seed, phones):
    await seed(READYYET_DEMO_PASSWORD=DEMO_PASSWORD, READYYET_REVIEWER_PASSWORD=REVIEWER_PASSWORD)
    oyster, reviewer, customer = phones(), phones(), phones()
    await sign_in(oyster, "oyster", DEMO_PASSWORD)
    await sign_in(reviewer, REVIEWER_LOGIN, REVIEWER_PASSWORD)
    ticket = (await oyster.post("/api/vendor/tickets")).json()
    await claim(customer, ticket)

    refused = await reviewer.post(f"/api/vendor/tickets/{ticket['id']}/ready")
    board = (await customer.get("/api/markets/1/board")).json()

    assert refused.status_code == 403
    assert refused.json()["code"] == "not_your_ticket"
    assert [t["state"] for t in board["tickets"]] == ["waiting"]


def printed_password(out: str, login: str) -> str:
    """The password the seed command printed on the line for `login`."""
    [line] = [line for line in out.splitlines() if f"login: {login} " in line]
    return line.rsplit("password: ", 1)[1].strip()


async def test_without_the_variable_seeding_prints_a_generated_password_that_signs_in(
    seed, phones
):
    out = await seed(READYYET_DEMO_PASSWORD=DEMO_PASSWORD)
    password = printed_password(out, REVIEWER_LOGIN)

    signed_in = await sign_in(phones(), REVIEWER_LOGIN, password)

    assert REVIEWER_NAME in out
    assert password not in ("", DEMO_PASSWORD, "(READYYET_DEMO_PASSWORD)")
    assert signed_in.status_code == 200
    assert signed_in.json()["display_name"] == REVIEWER_NAME


async def test_a_configured_password_is_never_printed_or_logged(seed, phones, caplog):
    caplog.set_level(logging.DEBUG)
    out = await seed(READYYET_REVIEWER_PASSWORD=REVIEWER_PASSWORD)
    reviewer = phones()
    await sign_in(reviewer, REVIEWER_LOGIN, REVIEWER_PASSWORD)
    await sign_in(phones(), REVIEWER_LOGIN, "wrong-" + REVIEWER_PASSWORD)
    await reviewer.post("/api/vendor/tickets")

    server_lines = [r.getMessage() for r in caplog.records if not r.name.startswith("httpx")]

    assert printed_password(out, REVIEWER_LOGIN) == "(READYYET_REVIEWER_PASSWORD)"
    assert REVIEWER_PASSWORD not in out
    assert server_lines  # the requests were logged
    assert not [line for line in server_lines if REVIEWER_PASSWORD in line]
