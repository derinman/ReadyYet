"""Guessing Vendor passwords is stopped: after too many wrong passwords for one
login from one client address in a short time, sign-ins for that login from that
address are refused with 429, even with the right password.

The limit: 5 failed sign-ins per login per client address per 10-minute window.
"""

import logging

import pytest

pytestmark = pytest.mark.usefixtures("clock")

LIMIT = 5
COOKIE = "ry_vendor_session"


async def sign_in(client, login, password, cf_ip=None):
    headers = {"CF-Connecting-IP": cf_ip} if cf_ip else {}
    return await client.post(
        "/api/vendor/sign-in", json={"login": login, "password": password}, headers=headers
    )


async def guess(client, vendor, times, cf_ip=None):
    for i in range(times):
        response = await sign_in(client, vendor.login, f"wrong-{i}", cf_ip)
        assert response.status_code == 401


@pytest.fixture
def vendor(seeded):
    return seeded.vendors[0]


async def test_the_sixth_wrong_password_gets_429_in_the_error_shape(client, vendor):
    await guess(client, vendor, LIMIT)

    response = await sign_in(client, vendor.login, "wrong-again")

    assert response.status_code == 429
    assert response.json() == {
        "code": "too_many_sign_ins",
        "message": "Too many sign-in attempts. Please wait a few minutes and try again.",
        "field": None,
    }


async def test_while_over_the_limit_the_right_password_also_gets_429(client, vendor):
    await guess(client, vendor, LIMIT)

    response = await sign_in(client, vendor.login, vendor.password)

    assert response.status_code == 429
    assert "set-cookie" not in response.headers


async def test_the_right_password_still_signs_in_up_to_the_limit(client, vendor):
    await guess(client, vendor, LIMIT - 1)

    response = await sign_in(client, vendor.login, vendor.password)

    assert response.status_code == 200


async def test_successful_sign_ins_do_not_count(client, vendor):
    for _ in range(LIMIT + 2):
        assert (await sign_in(client, vendor.login, vendor.password)).status_code == 200
    await guess(client, vendor, LIMIT - 1)

    assert (await sign_in(client, vendor.login, vendor.password)).status_code == 200


async def test_a_successful_sign_in_does_not_reset_the_count(client, vendor):
    await guess(client, vendor, LIMIT - 1)
    assert (await sign_in(client, vendor.login, vendor.password)).status_code == 200
    await guess(client, vendor, 1)

    assert (await sign_in(client, vendor.login, vendor.password)).status_code == 429


async def test_sign_in_is_allowed_again_in_the_next_window(client, vendor, clock):
    clock.set_local("2026-12-12 19:00")
    await guess(client, vendor, LIMIT)

    clock.set_local("2026-12-12 19:09")
    assert (await sign_in(client, vendor.login, vendor.password)).status_code == 429
    clock.set_local("2026-12-12 19:10")
    assert (await sign_in(client, vendor.login, vendor.password)).status_code == 200


async def test_another_login_from_the_same_address_is_unaffected(client, seeded):
    guessed, other = seeded.vendors[0], seeded.vendors[1]
    await guess(client, guessed, LIMIT)

    response = await sign_in(client, other.login, other.password)

    assert response.status_code == 200


async def test_the_same_login_from_another_address_is_unaffected(new_client, vendor):
    await guess(new_client("203.0.113.7"), vendor, LIMIT)

    response = await sign_in(new_client("198.51.100.20"), vendor.login, vendor.password)

    assert response.status_code == 200


async def test_a_signed_in_vendor_keeps_their_session(new_client, vendor):
    phone = new_client("198.51.100.20")
    assert (await sign_in(phone, vendor.login, vendor.password)).status_code == 200
    guesser = new_client("198.51.100.20")
    await guess(guesser, vendor, LIMIT)
    assert (await sign_in(guesser, vendor.login, vendor.password)).status_code == 429

    assert (await phone.get("/api/vendor/me")).status_code == 200


async def test_a_made_up_cloudflare_header_does_not_escape_the_limit_locally(
    new_client, vendor
):
    """Not behind Cloudflare, anyone can send CF-Connecting-IP, so it is ignored."""
    guesser = new_client("203.0.113.7")
    for i in range(LIMIT):
        response = await sign_in(guesser, vendor.login, f"wrong-{i}", cf_ip=f"192.0.2.{i}")
        assert response.status_code == 401

    response = await sign_in(guesser, vendor.login, vendor.password, cf_ip="198.51.100.20")

    assert response.status_code == 429


@pytest.mark.behind_cloudflare
async def test_behind_cloudflare_the_limit_is_per_cf_connecting_ip(new_client, vendor):
    """Behind Cloudflare every request comes from Cloudflare's edge; the client's
    own address is in CF-Connecting-IP, which Cloudflare sets."""
    edge = "172.68.0.1"
    await guess(new_client(edge), vendor, LIMIT, cf_ip="203.0.113.7")

    locked = await sign_in(new_client(edge), vendor.login, vendor.password, cf_ip="203.0.113.7")
    other = await sign_in(new_client(edge), vendor.login, vendor.password, cf_ip="198.51.100.20")

    assert locked.status_code == 429
    assert other.status_code == 200


async def test_the_sign_in_operation_documents_429(client):
    schema = (await client.get("/openapi.json")).json()

    operation = schema["paths"]["/api/vendor/sign-in"]["post"]
    ref = operation["responses"]["429"]["content"]["application/json"]["schema"]
    assert ref == {"$ref": "#/components/schemas/ErrorResponse"}
    assert "too_many_sign_ins" in operation["description"]


async def test_logs_from_sign_in_attempts_contain_no_password_token_or_cookie(
    client, vendor, caplog
):
    caplog.set_level(logging.DEBUG)
    signed_in = await sign_in(client, vendor.login, vendor.password)
    session_token = signed_in.cookies[COOKIE]  # the cookie's value is the session token
    await guess(client, vendor, LIMIT)
    assert (await sign_in(client, vendor.login, vendor.password)).status_code == 429
    await client.get("/api/vendor/me")

    secrets = [vendor.password, session_token, *(f"wrong-{i}" for i in range(LIMIT))]
    server_lines = [r.getMessage() for r in caplog.records if not r.name.startswith("httpx")]
    assert "POST /api/vendor/sign-in 429" in server_lines
    for line in server_lines:
        assert not any(secret in line for secret in secrets), line
