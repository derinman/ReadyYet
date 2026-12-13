"""The Customer's Board carries the Market's Map: its picture and a pin for each
Vendor the Customer holds a live (Waiting or Ready) Ticket from."""

import pytest

pytestmark = pytest.mark.usefixtures("clock")

# The demo seed's Map picture and pins (fractions of the picture's width, height).
DEMO_PICTURE = "/map-demo.svg"
OYSTER_PIN = (0.20, 0.30)
CHICKEN_PIN = (0.45, 0.30)


async def signed_in(client, vendor):
    response = await client.post(
        "/api/vendor/sign-in", json={"login": vendor.login, "password": vendor.password}
    )
    assert response.status_code == 200
    return client


async def claim_from(customer, vendor_client) -> int:
    """The Vendor issues a Ticket and the Customer Claims it; returns its id."""
    issued = await vendor_client.post("/api/vendor/tickets")
    assert issued.status_code == 201
    code = issued.json()["claim_url"].removeprefix("/claim/")
    claimed = await customer.post("/api/claims", json={"code": code})
    assert claimed.status_code == 200
    return issued.json()["id"]


async def board_map(customer, market_id) -> dict:
    response = await customer.get(f"/api/markets/{market_id}/board")
    assert response.status_code == 200
    return response.json()["map"]


@pytest.fixture
async def oyster(new_client, seeded):
    return await signed_in(new_client(), seeded.vendors[0])


async def test_board_includes_the_markets_map_picture(client, oyster, seeded):
    await claim_from(client, oyster)

    assert (await board_map(client, seeded.market_id))["picture"] == DEMO_PICTURE


async def test_one_pin_per_vendor_the_customer_holds_a_ticket_from(
    client, oyster, new_client, seeded
):
    chicken = await signed_in(new_client(), seeded.vendors[1])
    await claim_from(client, oyster)
    await claim_from(client, oyster)
    await claim_from(client, chicken)

    pins = (await board_map(client, seeded.market_id))["pins"]

    assert sorted(pins, key=lambda p: p["vendor_id"]) == [
        {
            "vendor_id": seeded.vendors[0].id,
            "vendor_name": seeded.vendors[0].display_name,
            "x": OYSTER_PIN[0],
            "y": OYSTER_PIN[1],
        },
        {
            "vendor_id": seeded.vendors[1].id,
            "vendor_name": seeded.vendors[1].display_name,
            "x": CHICKEN_PIN[0],
            "y": CHICKEN_PIN[1],
        },
    ]


async def move_to(vendor_client, ticket_id: int, state: str) -> None:
    """Bring a Claimed Waiting Ticket to `state` through the Vendor's move routes."""
    path = {"ready": ["ready"], "collected": ["ready", "collected"], "cancelled": ["cancelled"]}
    for target in path[state]:
        response = await vendor_client.post(f"/api/vendor/tickets/{ticket_id}/{target}")
        assert response.status_code == 200


@pytest.mark.parametrize(
    ("state", "has_pin"),
    [("ready", True), ("collected", False), ("cancelled", False)],
)
async def test_pins_only_for_vendors_with_a_live_ticket(
    client, oyster, new_client, seeded, state, has_pin
):
    chicken = await signed_in(new_client(), seeded.vendors[1])
    await claim_from(client, oyster)
    chicken_ticket = await claim_from(client, chicken)
    await move_to(chicken, chicken_ticket, state)

    pins = (await board_map(client, seeded.market_id))["pins"]

    pinned = {p["vendor_id"] for p in pins}
    expected = {seeded.vendors[0].id} | ({seeded.vendors[1].id} if has_pin else set())
    assert pinned == expected
