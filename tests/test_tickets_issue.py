"""A signed-in Vendor issues Tickets and sees today's live list."""

import re


async def sign_in(client, vendor):
    response = await client.post(
        "/api/vendor/sign-in", json={"login": vendor.login, "password": vendor.password}
    )
    assert response.status_code == 200


async def issue(client):
    response = await client.post("/api/vendor/tickets")
    assert response.status_code == 201, response.text
    return response.json()


async def test_issuing_returns_a_waiting_ticket_with_a_one_time_claim_url(client, seeded):
    await sign_in(client, seeded.vendors[0])

    response = await client.post("/api/vendor/tickets")

    assert response.status_code == 201
    ticket = response.json()
    assert isinstance(ticket["id"], int)
    assert ticket["number"] == 1
    assert ticket["state"] == "waiting"
    assert ticket["claimed"] is False
    # At least 128 random bits, URL-safe: 32 bytes of token_urlsafe is 43 characters.
    match = re.fullmatch(r"/claim/([A-Za-z0-9_-]+)", ticket["claim_url"])
    assert match and len(match.group(1)) >= 43


async def numbers_issued(client, count):
    return [(await issue(client))["number"] for _ in range(count)]


async def test_numbers_count_up_from_1_for_each_vendor(client, seeded, clock):
    await sign_in(client, seeded.vendors[0])
    assert await numbers_issued(client, 3) == [1, 2, 3]

    await sign_in(client, seeded.vendors[1])
    assert await numbers_issued(client, 2) == [1, 2]


async def test_a_ticket_at_0030_stays_on_the_previous_market_day(client, seeded, clock):
    await sign_in(client, seeded.vendors[0])
    clock.set_local("2026-12-12 23:50")
    assert await numbers_issued(client, 2) == [1, 2]

    clock.set_local("2026-12-13 00:30")
    assert await numbers_issued(client, 1) == [3]
    clock.set_local("2026-12-13 04:59")
    assert await numbers_issued(client, 1) == [4]


async def test_numbers_reset_after_the_0500_rollover(client, seeded, clock):
    await sign_in(client, seeded.vendors[0])
    clock.set_local("2026-12-13 00:30")
    assert await numbers_issued(client, 2) == [1, 2]

    clock.set_local("2026-12-13 05:00")
    assert await numbers_issued(client, 2) == [1, 2]


async def move(client, ticket_id, target):
    response = await client.post(f"/api/vendor/tickets/{ticket_id}/{target}")
    assert response.status_code == 200, response.text


async def claim(customer, ticket):
    code = ticket["claim_url"].removeprefix("/claim/")
    assert (await customer.post("/api/claims", json={"code": code})).status_code == 200


async def issue_all_999(client) -> list[dict]:
    tickets = [await issue(client) for _ in range(999)]
    assert [t["number"] for t in tickets] == list(range(1, 1000))
    return tickets


async def test_numbers_start_again_at_1_after_999(client, seeded, clock):
    await sign_in(client, seeded.vendors[0])
    tickets = await issue_all_999(client)
    await move(client, tickets[0]["id"], "cancelled")
    await move(client, tickets[1]["id"], "cancelled")

    assert await numbers_issued(client, 2) == [1, 2]


async def test_numbers_skip_any_number_still_waiting_or_ready(
    client, seeded, clock, new_client
):
    customer = new_client()
    await sign_in(client, seeded.vendors[0])
    tickets = await issue_all_999(client)
    one, two, three, five = tickets[0], tickets[1], tickets[2], tickets[4]
    for ticket in (two, three):
        await claim(customer, ticket)
        await move(client, ticket["id"], "ready")
    await move(client, three["id"], "collected")
    await move(client, five["id"], "cancelled")

    # 999 was the last issued: wrap to 1, skip 1 (Waiting), 2 (Ready) and 4 (Waiting).
    assert one["state"] == "waiting"
    assert await numbers_issued(client, 2) == [3, 5]


async def test_another_vendors_and_yesterdays_live_numbers_are_not_skipped(
    client, seeded, clock, new_client
):
    rival = new_client()
    await sign_in(rival, seeded.vendors[1])
    await issue(rival)
    await sign_in(client, seeded.vendors[0])
    clock.set_local("2026-12-11 19:00")
    await issue(client)

    clock.set_local("2026-12-12 19:00")
    assert await numbers_issued(client, 1) == [1]


async def test_many_issue_requests_at_the_same_time_all_get_different_numbers(
    client, seeded, clock
):
    import asyncio

    await sign_in(client, seeded.vendors[0])

    responses = await asyncio.gather(*(client.post("/api/vendor/tickets") for _ in range(30)))

    assert [r.status_code for r in responses] == [201] * 30
    assert sorted(r.json()["number"] for r in responses) == list(range(1, 31))


async def test_issuing_returns_409_when_all_999_numbers_are_live(client, seeded, clock):
    await sign_in(client, seeded.vendors[0])
    assert await numbers_issued(client, 999) == list(range(1, 1000))

    response = await client.post("/api/vendor/tickets")

    assert response.status_code == 409
    assert response.json()["code"] == "numbers_exhausted"


async def test_listing_shows_only_this_vendors_live_tickets_for_today_newest_first(
    client, seeded, clock, new_client
):
    customer, rival = new_client(), new_client()
    await sign_in(rival, seeded.vendors[1])
    await issue(rival)
    await sign_in(client, seeded.vendors[0])
    clock.set_local("2026-12-11 19:00")
    await issue(client)  # yesterday's, still Waiting
    clock.set_local("2026-12-12 19:00")
    ready, collected, cancelled = await issue(client), await issue(client), await issue(client)
    for ticket in (ready, collected):
        await claim(customer, ticket)
        await move(client, ticket["id"], "ready")
    await move(client, collected["id"], "collected")
    await move(client, cancelled["id"], "cancelled")
    first = await issue(client)
    second = await issue(client)

    response = await client.get("/api/vendor/tickets")

    assert response.status_code == 200
    tickets = response.json()
    assert [(t["number"], t["state"], t["claimed"]) for t in tickets] == [
        (5, "waiting", False),
        (4, "waiting", False),
        (1, "ready", True),
    ]
    assert [t["id"] for t in tickets] == [second["id"], first["id"], ready["id"]]
    assert all("claim_url" not in t for t in tickets)
    code = second["claim_url"].removeprefix("/claim/")
    assert code not in response.text


async def test_listing_can_be_filtered_by_state(client, seeded, clock, new_client):
    await sign_in(client, seeded.vendors[0])
    ready, waiting = await issue(client), await issue(client)
    await claim(new_client(), ready)
    await move(client, ready["id"], "ready")

    ready_list = await client.get("/api/vendor/tickets", params={"state": "ready"})
    waiting_list = await client.get("/api/vendor/tickets", params={"state": "waiting"})

    assert [t["id"] for t in ready_list.json()] == [ready["id"]]
    assert [t["id"] for t in waiting_list.json()] == [waiting["id"]]


async def test_listing_rejects_an_unknown_state_naming_the_field(client, seeded, clock):
    await sign_in(client, seeded.vendors[0])

    response = await client.get("/api/vendor/tickets", params={"state": "collected"})

    assert response.status_code == 422
    assert response.json()["field"] == "state"


async def test_listing_follows_the_market_day(client, seeded, clock):
    await sign_in(client, seeded.vendors[0])
    clock.set_local("2026-12-13 00:30")
    await issue(client)

    clock.set_local("2026-12-13 04:59")
    assert len((await client.get("/api/vendor/tickets")).json()) == 1
    clock.set_local("2026-12-13 05:00")
    assert (await client.get("/api/vendor/tickets")).json() == []


async def test_ticket_routes_return_401_without_a_session(client):
    issued = await client.post("/api/vendor/tickets")
    listed = await client.get("/api/vendor/tickets")

    assert issued.status_code == listed.status_code == 401
    assert issued.json()["code"] == listed.json()["code"] == "not_signed_in"
