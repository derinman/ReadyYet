"""Vendor sign-in, the session cookie, Vendor-only routes and sign-out."""

COOKIE = "ry_vendor_session"


async def test_sign_in_sets_an_http_only_lax_session_cookie(client, seeded):
    vendor = seeded.vendors[0]

    response = await client.post(
        "/api/vendor/sign-in", json={"login": vendor.login, "password": vendor.password}
    )

    assert response.status_code == 200
    assert response.json() == {"id": vendor.id, "display_name": vendor.display_name}
    set_cookie = response.headers["set-cookie"]
    assert set_cookie.startswith(f"{COOKIE}=")
    assert "httponly" in set_cookie.lower()
    assert "samesite=lax" in set_cookie.lower()
    assert "secure" not in set_cookie.lower()


async def test_session_cookie_is_secure_when_configured_for_deployment(settings, db, seeded):
    import dataclasses

    import httpx

    from readyyet.app import create_app

    app = create_app(dataclasses.replace(settings, secure_cookies=True), db=db)
    vendor = seeded.vendors[0]
    # Plain http on purpose: wrangler dev reports http, so Secure must not follow the scheme.
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        response = await client.post(
            "/api/vendor/sign-in", json={"login": vendor.login, "password": vendor.password}
        )

    assert response.status_code == 200
    assert "secure" in response.headers["set-cookie"].lower()


async def test_wrong_login_and_wrong_password_get_the_same_401(client, seeded):
    vendor = seeded.vendors[0]

    wrong_password = await client.post(
        "/api/vendor/sign-in", json={"login": vendor.login, "password": "not-it"}
    )
    wrong_login = await client.post(
        "/api/vendor/sign-in", json={"login": "nobody", "password": vendor.password}
    )

    assert wrong_password.status_code == wrong_login.status_code == 401
    assert wrong_password.json() == wrong_login.json()
    assert wrong_password.json()["code"] == "invalid_credentials"
    assert "set-cookie" not in wrong_password.headers
    assert "set-cookie" not in wrong_login.headers


async def sign_in(client, vendor):
    response = await client.post(
        "/api/vendor/sign-in", json={"login": vendor.login, "password": vendor.password}
    )
    assert response.status_code == 200
    return response


async def test_signed_in_vendor_sees_who_they_are(client, seeded):
    vendor = seeded.vendors[1]
    await sign_in(client, vendor)

    response = await client.get("/api/vendor/me")

    assert response.status_code == 200
    assert response.json() == {"id": vendor.id, "display_name": vendor.display_name}


async def test_vendor_routes_return_401_without_a_session(client):
    response = await client.get("/api/vendor/me")

    assert response.status_code == 401
    assert response.json()["code"] == "not_signed_in"


async def test_vendor_routes_return_401_with_a_made_up_session(client):
    client.cookies.set(COOKIE, "made-up-token")

    response = await client.get("/api/vendor/me")

    assert response.status_code == 401
    assert response.json()["code"] == "not_signed_in"


async def test_sign_out_ends_the_session_and_the_old_cookie_stops_working(client, seeded):
    await sign_in(client, seeded.vendors[0])
    old_token = client.cookies[COOKIE]

    response = await client.post("/api/vendor/sign-out")

    assert response.status_code == 204
    assert response.headers["set-cookie"].startswith(f'{COOKIE}="";')
    assert "max-age=0" in response.headers["set-cookie"].lower()
    client.cookies.set(COOKIE, old_token)
    assert (await client.get("/api/vendor/me")).status_code == 401


async def test_sign_out_is_harmless_without_a_live_session(client):
    client.cookies.set(COOKIE, "expired-or-made-up")

    response = await client.post("/api/vendor/sign-out")

    assert response.status_code == 204
    assert response.headers["set-cookie"].startswith(f'{COOKIE}="";')
    assert "max-age=0" in response.headers["set-cookie"].lower()


async def test_vendor_requests_are_logged_with_the_vendor_id_but_no_secrets(
    client, seeded, caplog
):
    import logging

    caplog.set_level(logging.INFO, logger="readyyet.request")
    vendor = seeded.vendors[2]
    await sign_in(client, vendor)
    token = client.cookies[COOKIE]

    await client.get("/api/vendor/me")

    lines = [r.getMessage() for r in caplog.records if r.name == "readyyet.request"]
    assert lines == [
        f"POST /api/vendor/sign-in 200 vendor:{vendor.id}",
        f"GET /api/vendor/me 200 vendor:{vendor.id}",
    ]
    assert not any(token in line or vendor.password in line for line in lines)


async def test_sign_in_with_an_empty_login_names_the_field(client):
    response = await client.post("/api/vendor/sign-in", json={"login": "", "password": "x"})

    assert response.status_code == 422
    assert response.json()["field"] == "login"
