"""A Customer Claims a Ticket from a Vendor's QR code and sees it on the Board."""

import pytest

pytestmark = pytest.mark.usefixtures("clock")


@pytest.fixture
async def vendor_phone(new_client, seeded):
    """Vendor 0, signed in, on their own phone."""
    return await signed_in(new_client(), seeded.vendors[0])


async def signed_in(client, vendor):
    response = await client.post(
        "/api/vendor/sign-in", json={"login": vendor.login, "password": vendor.password}
    )
    assert response.status_code == 200
    return client


async def issue_code(vendor_client) -> tuple[int, str]:
    """Issue a Ticket; return its id and the Claim code from its QR URL."""
    response = await vendor_client.post("/api/vendor/tickets")
    assert response.status_code == 201
    ticket = response.json()
    return ticket["id"], ticket["claim_url"].removeprefix("/claim/")


async def claim(client, code):
    return await client.post("/api/claims", json={"code": code})


async def test_first_claim_creates_a_board_and_its_cookie(client, vendor_phone, seeded):
    ticket_id, code = await issue_code(vendor_phone)

    response = await claim(client, code)

    assert response.status_code == 200
    market_id = seeded.market_id
    assert response.json()["market_id"] == market_id
    cookie = response.headers["set-cookie"]
    assert cookie.startswith(f"ry_board_{market_id}=")
    assert "HttpOnly" in cookie and "samesite=lax" in cookie.lower()
    assert code not in cookie

    board = await client.get(f"/api/markets/{market_id}/board")
    assert board.status_code == 200
    assert board.json()["tickets"] == [
        {
            "id": ticket_id,
            "number": 1,
            "state": "waiting",
            "vendor_id": seeded.vendors[0].id,
            "vendor_name": seeded.vendors[0].display_name,
        }
    ]


async def board_ticket_ids(client, market_id) -> list[int]:
    response = await client.get(f"/api/markets/{market_id}/board")
    assert response.status_code == 200
    return [t["id"] for t in response.json()["tickets"]]


async def test_later_claims_in_the_market_go_onto_the_same_board(
    client, vendor_phone, new_client, seeded
):
    other_vendor = await signed_in(new_client(), seeded.vendors[1])
    first, first_code = await issue_code(vendor_phone)
    second, second_code = await issue_code(other_vendor)
    await claim(client, first_code)

    response = await claim(client, second_code)

    assert response.status_code == 200
    assert "set-cookie" not in response.headers
    assert await board_ticket_ids(client, seeded.market_id) == [second, first]


async def test_a_ticket_claimed_by_another_board_returns_409(
    client, vendor_phone, new_client, seeded
):
    ticket_id, code = await issue_code(vendor_phone)
    await claim(client, code)
    stranger = new_client()

    response = await claim(stranger, code)

    assert response.status_code == 409
    assert response.json()["code"] == "already_claimed"
    assert "set-cookie" not in response.headers
    assert await board_ticket_ids(client, seeded.market_id) == [ticket_id]


async def test_a_stranger_with_their_own_board_cannot_take_a_claimed_ticket(
    client, vendor_phone, new_client, seeded
):
    mine, my_code = await issue_code(vendor_phone)
    theirs, their_code = await issue_code(vendor_phone)
    stranger = new_client()
    await claim(client, my_code)
    await claim(stranger, their_code)

    response = await claim(stranger, my_code)

    assert response.status_code == 409
    assert await board_ticket_ids(client, seeded.market_id) == [mine]
    assert await board_ticket_ids(stranger, seeded.market_id) == [theirs]


async def test_an_unknown_code_returns_404(client, vendor_phone):
    await issue_code(vendor_phone)

    response = await claim(client, "not-a-real-code-" + "x" * 30)

    assert response.status_code == 404
    assert response.json()["code"] == "unknown_code"
    assert "set-cookie" not in response.headers


async def test_claiming_a_ticket_already_on_this_board_succeeds_and_changes_nothing(
    client, vendor_phone, seeded
):
    ticket_id, code = await issue_code(vendor_phone)
    await claim(client, code)
    before = (await client.get(f"/api/markets/{seeded.market_id}/board")).json()

    response = await claim(client, code)

    assert response.status_code == 200
    assert response.json() == {"market_id": seeded.market_id, "ticket_id": ticket_id}
    assert "set-cookie" not in response.headers
    assert (await client.get(f"/api/markets/{seeded.market_id}/board")).json() == before


async def test_the_board_returns_401_without_a_board_cookie(client, seeded):
    response = await client.get(f"/api/markets/{seeded.market_id}/board")

    assert response.status_code == 401
    assert response.json()["code"] == "no_board"


async def test_a_forged_board_cookie_returns_401(client, seeded):
    client.cookies.set(f"ry_board_{seeded.market_id}", "forged-token")

    response = await client.get(f"/api/markets/{seeded.market_id}/board")

    assert response.status_code == 401


async def test_security_another_boards_cookie_never_sees_these_tickets(
    client, vendor_phone, new_client, seeded
):
    mine, my_code = await issue_code(vendor_phone)
    _, their_code = await issue_code(vendor_phone)
    stranger = new_client()
    await claim(client, my_code)
    await claim(stranger, their_code)

    board = (await stranger.get(f"/api/markets/{seeded.market_id}/board")).json()
    single = await stranger.get(f"/api/markets/{seeded.market_id}/board/tickets/{mine}")

    assert mine not in [t["id"] for t in board["tickets"]]
    assert single.status_code == 404
    assert single.json()["code"] == "ticket_not_found"


async def test_security_a_ticket_not_on_the_board_is_404_whether_or_not_it_exists(
    client, vendor_phone, seeded
):
    _, code = await issue_code(vendor_phone)
    unclaimed, _ = await issue_code(vendor_phone)
    await claim(client, code)

    exists = await client.get(f"/api/markets/{seeded.market_id}/board/tickets/{unclaimed}")
    missing = await client.get(f"/api/markets/{seeded.market_id}/board/tickets/99999")

    assert exists.status_code == missing.status_code == 404
    assert exists.json() == missing.json()


async def test_one_ticket_on_my_board_shows_its_vendor_number_and_state(
    client, vendor_phone, seeded
):
    ticket_id, code = await issue_code(vendor_phone)
    await claim(client, code)

    response = await client.get(f"/api/markets/{seeded.market_id}/board/tickets/{ticket_id}")

    assert response.status_code == 200
    assert response.json() == {
        "id": ticket_id,
        "number": 1,
        "state": "waiting",
        "vendor_id": seeded.vendors[0].id,
        "vendor_name": seeded.vendors[0].display_name,
    }


async def test_a_board_cookie_works_only_in_its_own_market(client, vendor_phone, seeded):
    _, code = await issue_code(vendor_phone)
    await claim(client, code)
    token = client.cookies.get(f"ry_board_{seeded.market_id}")
    other_market = seeded.market_id + 1
    client.cookies.set(f"ry_board_{other_market}", token)

    response = await client.get(f"/api/markets/{other_market}/board")

    assert response.status_code == 401


async def test_after_a_claim_the_vendors_live_list_shows_it_claimed(client, vendor_phone):
    ticket_id, code = await issue_code(vendor_phone)
    await claim(client, code)

    tickets = (await vendor_phone.get("/api/vendor/tickets")).json()

    assert [(t["id"], t["claimed"]) for t in tickets] == [(ticket_id, True)]


async def test_two_boards_racing_for_one_ticket_only_one_wins(
    vendor_phone, new_client, seeded
):
    import asyncio

    _, code = await issue_code(vendor_phone)
    phones = [new_client() for _ in range(5)]

    responses = await asyncio.gather(*(claim(p, code) for p in phones))

    assert sorted(r.status_code for r in responses) == [200, 409, 409, 409, 409]


async def test_a_malformed_claim_names_the_field(client):
    response = await client.post("/api/claims", json={})

    assert response.status_code == 422
    assert response.json()["field"] == "code"


async def test_the_claim_log_names_the_board_but_never_the_code_or_token(
    client, vendor_phone, seeded, caplog
):
    import logging

    _, code = await issue_code(vendor_phone)
    caplog.set_level(logging.DEBUG)

    await claim(client, code)
    await client.get(f"/api/markets/{seeded.market_id}/board")

    token = client.cookies.get(f"ry_board_{seeded.market_id}")
    lines = [r.getMessage() for r in caplog.records if r.name == "readyyet.request"]
    assert lines == [
        "POST /api/claims 200 board:1",
        "GET /api/markets/{market_id}/board 200 board:1",
    ]
    server_lines = [r.getMessage() for r in caplog.records if not r.name.startswith("httpx")]
    assert not any(code in line or token in line for line in server_lines)
