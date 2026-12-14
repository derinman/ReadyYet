"""SQL injection payloads in the sign-in and the Claim are treated as plain data.

All SQL is parameterized (ADR 0001); these tests show it from the outside.
"""

import pytest

pytestmark = pytest.mark.usefixtures("clock")

SESSION_COOKIE = "ry_vendor_session"


async def test_an_injection_login_gets_the_ordinary_401_and_the_real_vendor_still_signs_in(
    client, seeded
):
    vendor = seeded.vendors[0]

    # With the real password: if the login reached SQL as text, `OR 1=1` would
    # find a Vendor row and this password would match it.
    injected = await client.post(
        "/api/vendor/sign-in", json={"login": "' OR 1=1 --", "password": vendor.password}
    )
    wrong = await client.post(
        "/api/vendor/sign-in", json={"login": "nobody", "password": vendor.password}
    )

    assert injected.status_code == 401
    assert injected.json() == wrong.json()
    assert injected.json()["code"] == "invalid_credentials"
    assert "set-cookie" not in injected.headers

    real = await client.post(
        "/api/vendor/sign-in", json={"login": vendor.login, "password": vendor.password}
    )
    assert real.status_code == 200
    assert real.json() == {"id": vendor.id, "display_name": vendor.display_name}
    assert real.headers["set-cookie"].startswith(f"{SESSION_COOKIE}=")


async def test_an_injection_claim_code_gets_404_and_leaves_the_vendors_tickets_waiting(
    new_client, seeded
):
    vendor_phone, customer = new_client(), new_client()
    vendor = seeded.vendors[0]
    signed_in = await vendor_phone.post(
        "/api/vendor/sign-in", json={"login": vendor.login, "password": vendor.password}
    )
    assert signed_in.status_code == 200
    issued = await vendor_phone.post("/api/vendor/tickets")
    assert issued.status_code == 201
    before = await vendor_phone.get("/api/vendor/tickets")

    response = await customer.post("/api/claims", json={"code": "x' OR '1'='1"})

    assert response.status_code == 404
    assert response.json()["code"] == "unknown_code"
    assert "set-cookie" not in response.headers
    after = await vendor_phone.get("/api/vendor/tickets")
    assert after.json() == before.json()
    assert [(t["state"], t["claimed"]) for t in after.json()] == [("waiting", False)]
