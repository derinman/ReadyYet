"""Guessing Claim codes is slowed down: after too many unknown codes from one
client address in a short time, Claims from it are refused with 429.

The limit: 10 unknown codes per client address per 10-minute window.
"""

import pytest

pytestmark = pytest.mark.usefixtures("clock")

LIMIT = 10


async def signed_in(client, vendor):
    response = await client.post(
        "/api/vendor/sign-in", json={"login": vendor.login, "password": vendor.password}
    )
    assert response.status_code == 200
    return client


@pytest.fixture
async def vendor_phone(new_client, seeded):
    return await signed_in(new_client(), seeded.vendors[0])


async def issue_code(vendor_client) -> str:
    response = await vendor_client.post("/api/vendor/tickets")
    assert response.status_code == 201
    return response.json()["claim_url"].removeprefix("/claim/")


async def claim(client, code, cf_ip=None):
    headers = {"CF-Connecting-IP": cf_ip} if cf_ip else {}
    return await client.post("/api/claims", json={"code": code}, headers=headers)


async def guess(client, times, cf_ip=None):
    for i in range(times):
        response = await claim(client, f"guess-{i}", cf_ip)
        assert response.status_code == 404


async def test_going_past_the_limit_returns_429_in_the_error_shape(client, vendor_phone):
    await guess(client, LIMIT)
    code = await issue_code(vendor_phone)

    response = await claim(client, code)

    assert response.status_code == 429
    body = response.json()
    assert body["code"] == "too_many_claims"
    assert body["message"]


async def test_a_real_code_is_still_claimed_up_to_the_limit(client, vendor_phone):
    await guess(client, LIMIT - 1)
    code = await issue_code(vendor_phone)

    response = await claim(client, code)

    assert response.status_code == 200


async def test_claims_are_allowed_again_after_the_window(client, vendor_phone, clock):
    clock.set_local("2026-12-12 19:00")
    await guess(client, LIMIT)
    code = await issue_code(vendor_phone)

    clock.set_local("2026-12-12 19:09")
    assert (await claim(client, code)).status_code == 429
    clock.set_local("2026-12-12 19:10")
    assert (await claim(client, code)).status_code == 200


async def test_the_limit_is_per_client_address(vendor_phone, new_client):
    await guess(new_client("203.0.113.7"), LIMIT)
    code = await issue_code(vendor_phone)

    response = await claim(new_client("198.51.100.20"), code)

    assert response.status_code == 200


async def test_a_made_up_cloudflare_header_does_not_escape_the_limit_locally(
    vendor_phone, new_client
):
    """Not behind Cloudflare, anyone can send CF-Connecting-IP, so it is ignored."""
    guesser = new_client("203.0.113.7")
    for i in range(LIMIT):
        assert (await claim(guesser, f"guess-{i}", cf_ip=f"192.0.2.{i}")).status_code == 404
    code = await issue_code(vendor_phone)

    response = await claim(guesser, code, cf_ip="198.51.100.20")

    assert response.status_code == 429


@pytest.mark.behind_cloudflare
async def test_behind_cloudflare_the_limit_is_per_cf_connecting_ip(vendor_phone, new_client):
    """Behind Cloudflare every request comes from Cloudflare's edge; the client's
    own address is in CF-Connecting-IP, which Cloudflare sets."""
    edge = "172.68.0.1"
    await guess(new_client(edge), LIMIT, cf_ip="203.0.113.7")
    code = await issue_code(vendor_phone)

    assert (await claim(new_client(edge), code, cf_ip="203.0.113.7")).status_code == 429
    assert (await claim(new_client(edge), code, cf_ip="198.51.100.20")).status_code == 200


async def test_an_evening_of_normal_claims_is_never_limited(
    client, vendor_phone, new_client, seeded, clock
):
    """Many Customers behind one address (the Market's Wi-Fi) each Claim a few
    Tickets over an evening, with an occasional mistyped code."""
    customers = [new_client() for _ in range(5)]
    for minute in range(0, 60, 2):
        clock.set_local(f"2026-12-12 19:{minute:02d}")
        customer = customers[minute % len(customers)]
        code = await issue_code(vendor_phone)
        assert (await claim(customer, code)).status_code == 200
        assert (await claim(customer, code)).status_code == 200  # the same Claim again
        if minute % 10 == 0:
            assert (await claim(customer, "mistyped")).status_code == 404
