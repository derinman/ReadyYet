"""Every error comes back in one shape: {"code", "message", "field"}."""

import httpx
import pytest
from fastapi import APIRouter
from pydantic import BaseModel, Field


async def test_unknown_api_route_returns_404_in_the_error_shape(client):
    response = await client.get("/api/no-such-thing")

    assert response.status_code == 404
    assert response.json() == {
        "code": "not_found",
        "message": "Not found.",
        "field": None,
    }


# A probe router mounted on the real app exercises the app-wide error handling
# over HTTP: one body with several kinds of field, and a route that crashes on
# purpose, which no product route should do.


class _Probe(BaseModel):
    login: str = Field(min_length=1)
    count: int


@pytest.fixture
def probe(app):
    router = APIRouter(prefix="/api/probe")

    @router.post("/echo")
    async def echo(body: _Probe) -> _Probe:
        return body

    @router.get("/crash")
    async def crash() -> None:
        raise RuntimeError("SELECT password_hash FROM vendors -- secret detail")

    app.include_router(router)


async def test_malformed_body_returns_422_naming_the_field(client, probe):
    response = await client.post("/api/probe/echo", json={"login": "a", "count": "many"})

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["field"] == "count"
    assert "count" in body["message"]
    assert set(body) == {"code", "message", "field"}


async def test_missing_body_field_returns_422_naming_the_field(client, probe):
    response = await client.post("/api/probe/echo", json={"count": 1})

    assert response.status_code == 422
    assert response.json()["field"] == "login"


async def test_unexpected_failure_returns_500_without_internal_details(app, probe):
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as c:
        response = await c.get("/api/probe/crash")

    assert response.status_code == 500
    assert response.json() == {
        "code": "internal_error",
        "message": "Something went wrong. Please try again.",
        "field": None,
    }
    assert "SELECT" not in response.text
    assert "Traceback" not in response.text
