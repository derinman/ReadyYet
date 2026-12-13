"""The Vendor moves Tickets (Ready, Collected, Cancelled) and the Board follows."""

import pytest

pytestmark = pytest.mark.usefixtures("clock")


async def signed_in(client, vendor):
    response = await client.post(
        "/api/vendor/sign-in", json={"login": vendor.login, "password": vendor.password}
    )
    assert response.status_code == 200
    return client


async def issue(vendor_client) -> dict:
    response = await vendor_client.post("/api/vendor/tickets")
    assert response.status_code == 201
    return response.json()


async def claim(customer_client, ticket) -> None:
    code = ticket["claim_url"].removeprefix("/claim/")
    response = await customer_client.post("/api/claims", json={"code": code})
    assert response.status_code == 200


async def move(vendor_client, ticket_id, target):
    return await vendor_client.post(f"/api/vendor/tickets/{ticket_id}/{target}")


async def board_states(customer_client, market_id) -> dict[int, str]:
    response = await customer_client.get(f"/api/markets/{market_id}/board")
    assert response.status_code == 200
    return {t["id"]: t["state"] for t in response.json()["tickets"]}


@pytest.fixture
async def vendor(new_client, seeded):
    """Vendor 0, signed in on their own phone."""
    return await signed_in(new_client(), seeded.vendors[0])


async def test_full_flow_issue_claim_ready_on_the_board_then_collected(
    client, vendor, seeded
):
    ticket = await issue(vendor)
    await claim(client, ticket)

    ready = await move(vendor, ticket["id"], "ready")

    assert ready.status_code == 200
    assert ready.json() == {
        "id": ticket["id"],
        "number": ticket["number"],
        "state": "ready",
        "claimed": True,
        "created_at": ticket["created_at"],
    }
    assert await board_states(client, seeded.market_id) == {ticket["id"]: "ready"}

    collected = await move(vendor, ticket["id"], "collected")

    assert collected.status_code == 200
    assert collected.json()["state"] == "collected"
    assert await board_states(client, seeded.market_id) == {ticket["id"]: "collected"}


async def ticket_in(state, vendor, customer, *, claimed=True) -> dict:
    """A Ticket of `vendor` brought to `state` through the API."""
    ticket = await issue(vendor)
    if claimed:
        await claim(customer, ticket)
    path = {
        "waiting": [],
        "ready": ["ready"],
        "collected": ["ready", "collected"],
        "cancelled": ["cancelled"],
    }[state]
    for target in path:
        assert (await move(vendor, ticket["id"], target)).status_code == 200
    return ticket


async def state_of(vendor, ticket_id) -> tuple[str, bool]:
    response = await vendor.get(f"/api/vendor/tickets/{ticket_id}")
    assert response.status_code == 200
    return response.json()["state"], response.json()["claimed"]


@pytest.mark.parametrize(
    ("start", "target", "claimed"),
    [
        ("waiting", "ready", True),
        ("ready", "collected", True),
        ("waiting", "cancelled", True),
        ("waiting", "cancelled", False),
        ("ready", "cancelled", True),
    ],
)
async def test_allowed_moves_return_200_with_the_updated_ticket(
    client, vendor, start, target, claimed
):
    ticket = await ticket_in(start, vendor, client, claimed=claimed)

    response = await move(vendor, ticket["id"], target)

    assert response.status_code == 200
    assert response.json()["id"] == ticket["id"]
    assert response.json()["state"] == target
    assert await state_of(vendor, ticket["id"]) == (target, claimed)


@pytest.mark.parametrize(
    ("start", "target", "claimed"),
    [
        ("waiting", "ready", False),  # nobody has Claimed it
        ("waiting", "collected", True),
        ("ready", "ready", True),
        ("collected", "ready", True),
        ("collected", "collected", True),
        ("collected", "cancelled", True),
        ("cancelled", "ready", True),
        ("cancelled", "collected", True),
        ("cancelled", "cancelled", True),
        ("cancelled", "cancelled", False),
    ],
)
async def test_every_other_move_returns_409_and_leaves_the_ticket_unchanged(
    client, vendor, start, target, claimed
):
    ticket = await ticket_in(start, vendor, client, claimed=claimed)

    response = await move(vendor, ticket["id"], target)

    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "move_not_allowed"
    assert body["message"]
    assert await state_of(vendor, ticket["id"]) == (start, claimed)


async def test_of_two_racing_moves_exactly_one_wins_and_the_other_gets_409(client, vendor):
    import asyncio

    ticket = await ticket_in("ready", vendor, client)

    collected, cancelled = await asyncio.gather(
        move(vendor, ticket["id"], "collected"), move(vendor, ticket["id"], "cancelled")
    )

    assert sorted([collected.status_code, cancelled.status_code]) == [200, 409]
    winner = "collected" if collected.status_code == 200 else "cancelled"
    assert await state_of(vendor, ticket["id"]) == (winner, True)


@pytest.mark.parametrize("target", ["ready", "collected", "cancelled"])
async def test_vendor_b_moving_vendor_as_ticket_gets_403_and_it_stays_unchanged(
    client, vendor, new_client, seeded, target
):
    ticket = await ticket_in("ready" if target == "collected" else "waiting", vendor, client)
    before = await state_of(vendor, ticket["id"])
    vendor_b = await signed_in(new_client(), seeded.vendors[1])

    response = await move(vendor_b, ticket["id"], target)

    assert response.status_code == 403
    assert response.json()["code"] == "not_your_ticket"
    assert await state_of(vendor, ticket["id"]) == before


async def test_vendor_b_reading_vendor_as_ticket_gets_403(client, vendor, new_client, seeded):
    ticket = await issue(vendor)
    vendor_b = await signed_in(new_client(), seeded.vendors[1])

    response = await vendor_b.get(f"/api/vendor/tickets/{ticket['id']}")

    assert response.status_code == 403
    assert "number" not in response.json() and "state" not in response.json()
    assert all(t["id"] != ticket["id"] for t in (await vendor_b.get("/api/vendor/tickets")).json())


@pytest.mark.parametrize(
    "path", ["/999999", "/999999/ready", "/999999/collected", "/999999/cancelled"]
)
async def test_an_unknown_ticket_returns_404(vendor, path):
    method = vendor.get if path == "/999999" else vendor.post

    response = await method(f"/api/vendor/tickets{path}")

    assert response.status_code == 404
    assert response.json()["code"] == "ticket_not_found"


@pytest.mark.parametrize("path", ["/1", "/1/ready", "/1/collected", "/1/cancelled"])
async def test_ticket_routes_need_a_vendor_session(client, vendor, path):
    await issue(vendor)
    method = client.get if path == "/1" else client.post

    response = await method(f"/api/vendor/tickets{path}")

    assert response.status_code == 401
    assert response.json()["code"] == "not_signed_in"
