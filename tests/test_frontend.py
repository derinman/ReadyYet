"""The built front end is served at the same address as the API."""

import pytest


@pytest.fixture
def built_asset(settings):
    assets = settings.static_dir / "assets"
    assets.mkdir()
    (assets / "app.js").write_text("console.log('ready')")


async def test_root_serves_the_front_end(client):
    response = await client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "<title>ReadyYet</title>" in response.text


async def test_built_assets_are_served(client, built_asset):
    response = await client.get("/assets/app.js")

    assert response.status_code == 200
    assert response.text == "console.log('ready')"


async def test_front_end_routes_fall_back_to_index_html(client):
    response = await client.get("/vendor")

    assert response.status_code == 200
    assert "<title>ReadyYet</title>" in response.text


async def test_missing_asset_returns_404_in_the_error_shape(client):
    response = await client.get("/assets/missing.js")

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"
