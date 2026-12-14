"""`uv run seed-reviewer`: add or reset the reviewer Vendor 「評審試用攤」 on a
database that is already seeded, without reseeding it.

Each test seeds a database the way the live D1 was seeded, before the reviewer
Vendor existed: the `uv run seed-d1` file without the reviewer's row. It then runs
the command, feeds its standard output to the database the way
`wrangler d1 execute --file` does, and talks to the app over HTTP. Tests check
only what a client sees: the command's output and exit, status codes, response
bodies.
"""

import asyncio
import logging
import sqlite3

import pytest

from readyyet import cli
from test_reviewer_vendor import claim, phones, sign_in  # noqa: F401  (phones is a fixture)

REVIEWER_LOGIN = "reviewer"
REVIEWER_NAME = "評審試用攤"
DEMO_PASSWORD = "test-demo-pass"
FIRST_PASSWORD = "first-reviewer-pass"
SECOND_PASSWORD = "second-reviewer-pass"


def execute_file(settings, sql: str) -> None:
    """Run SQL against the test's database, as `wrangler d1 execute --file` does."""
    with sqlite3.connect(settings.db_path) as conn:
        conn.executescript(sql)


@pytest.fixture
async def live_like_database(monkeypatch, capsys, settings, tmp_path):
    """A database seeded by `uv run seed-d1` with the reviewer Vendor's row left
    out, as on the live D1 today."""
    monkeypatch.setenv("READYYET_DEMO_PASSWORD", DEMO_PASSWORD)
    monkeypatch.delenv("READYYET_REVIEWER_PASSWORD", raising=False)
    sql_path = tmp_path / "seed-d1.sql"
    monkeypatch.setattr("sys.argv", ["seed-d1", str(sql_path)])
    await asyncio.to_thread(cli.seed_d1)
    capsys.readouterr()
    lines = sql_path.read_text(encoding="utf-8").splitlines(keepends=True)
    without_reviewer = [line for line in lines if f"'{REVIEWER_LOGIN}'" not in line]
    assert len(without_reviewer) == len(lines) - 1
    execute_file(settings, "".join(without_reviewer))


@pytest.fixture
def run_command(monkeypatch, capsys):
    """Run `uv run seed-reviewer` with the given password (None: the variable
    unset); return (exit code, stdout, stderr)."""

    async def run(password: str | None) -> tuple[int, str, str]:
        if password is None:
            monkeypatch.delenv("READYYET_REVIEWER_PASSWORD", raising=False)
        else:
            monkeypatch.setenv("READYYET_REVIEWER_PASSWORD", password)
        monkeypatch.setattr("sys.argv", ["seed-reviewer"])
        code = 0
        try:
            await asyncio.to_thread(cli.seed_reviewer)
        except SystemExit as exit:
            code = exit.code if isinstance(exit.code, int) else 1
        out, err = capsys.readouterr()
        return code, out, err

    return run


async def test_after_the_commands_sql_the_reviewer_signs_in_with_the_configured_password(
    live_like_database, run_command, settings, phones
):
    before = await sign_in(phones(), REVIEWER_LOGIN, FIRST_PASSWORD)
    code, out, _ = await run_command(FIRST_PASSWORD)
    execute_file(settings, out)

    signed_in = await sign_in(phones(), REVIEWER_LOGIN, FIRST_PASSWORD)

    assert before.status_code == 401
    assert code == 0
    assert signed_in.status_code == 200
    assert signed_in.json()["display_name"] == REVIEWER_NAME


async def add_reviewer(run_command, settings, password: str) -> None:
    code, out, _ = await run_command(password)
    assert code == 0
    execute_file(settings, out)


async def test_the_added_reviewer_moves_its_own_ticket_and_the_board_shows_its_pin(
    live_like_database, run_command, settings, phones
):
    await add_reviewer(run_command, settings, FIRST_PASSWORD)
    reviewer, customer = phones(), phones()
    me = (await sign_in(reviewer, REVIEWER_LOGIN, FIRST_PASSWORD)).json()

    ticket = (await reviewer.post("/api/vendor/tickets")).json()
    await claim(customer, ticket)
    ready = await reviewer.post(f"/api/vendor/tickets/{ticket['id']}/ready")
    board = (await customer.get("/api/markets/1/board")).json()  # the seed's only Market

    assert ready.status_code == 200
    assert ready.json()["state"] == "ready"
    assert [(t["vendor_name"], t["number"], t["state"]) for t in board["tickets"]] == [
        (REVIEWER_NAME, 1, "ready")
    ]
    assert board["map"]["pins"] == [
        {"vendor_id": me["id"], "vendor_name": REVIEWER_NAME, "x": 0.85, "y": 0.70}
    ]


async def test_the_added_reviewer_cannot_move_a_demo_vendors_ticket_and_demo_vendors_are_unchanged(
    live_like_database, run_command, settings, phones
):
    oyster, customer = phones(), phones()
    await sign_in(oyster, "oyster", DEMO_PASSWORD)
    ticket = (await oyster.post("/api/vendor/tickets")).json()
    await claim(customer, ticket)
    oyster_before = (await oyster.get("/api/vendor/tickets")).json()

    await add_reviewer(run_command, settings, FIRST_PASSWORD)
    reviewer = phones()
    await sign_in(reviewer, REVIEWER_LOGIN, FIRST_PASSWORD)
    refused = await reviewer.post(f"/api/vendor/tickets/{ticket['id']}/ready")
    oyster_again = phones()
    demo_sign_ins = [(await sign_in(oyster_again, "oyster", DEMO_PASSWORD)).status_code] + [
        (await sign_in(phones(), login, DEMO_PASSWORD)).status_code
        for login in ("chicken", "douhua", "sausage", "bubbletea")
    ]
    oyster_after = (await oyster_again.get("/api/vendor/tickets")).json()

    assert refused.status_code == 403
    assert refused.json()["code"] == "not_your_ticket"
    assert demo_sign_ins == [200] * 5
    assert oyster_after == oyster_before
    assert [t["state"] for t in oyster_after] == ["waiting"]


async def test_running_it_again_with_a_new_password_resets_the_reviewers_password(
    live_like_database, run_command, settings, phones
):
    await add_reviewer(run_command, settings, FIRST_PASSWORD)
    await add_reviewer(run_command, settings, SECOND_PASSWORD)

    new = await sign_in(phones(), REVIEWER_LOGIN, SECOND_PASSWORD)
    old = await sign_in(phones(), REVIEWER_LOGIN, FIRST_PASSWORD)

    assert new.status_code == 200
    assert new.json()["display_name"] == REVIEWER_NAME
    assert old.status_code == 401


async def test_the_password_is_never_printed_or_logged(
    live_like_database, run_command, settings, phones, caplog
):
    caplog.set_level(logging.DEBUG)
    code, out, err = await run_command(FIRST_PASSWORD)
    execute_file(settings, out)
    reviewer = phones()
    await sign_in(reviewer, REVIEWER_LOGIN, FIRST_PASSWORD)
    await sign_in(phones(), REVIEWER_LOGIN, "wrong-" + FIRST_PASSWORD)
    await reviewer.post("/api/vendor/tickets")

    server_lines = [r.getMessage() for r in caplog.records if not r.name.startswith("httpx")]

    assert code == 0
    assert FIRST_PASSWORD not in out
    assert FIRST_PASSWORD not in err
    assert "password: (READYYET_REVIEWER_PASSWORD)" in err
    assert "))" not in err
    assert server_lines  # the requests were logged
    assert not [line for line in server_lines if FIRST_PASSWORD in line]


async def test_without_the_variable_it_exits_non_zero_and_prints_no_sql(run_command):
    code, out, err = await run_command(None)

    assert code != 0
    assert out == ""
    assert "READYYET_REVIEWER_PASSWORD" in err
