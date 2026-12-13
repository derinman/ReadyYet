import logging

SECRET = "s3cr3t-token-value"


def _request_lines(caplog) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == "readyyet.request"]


async def test_request_log_records_method_route_and_status(client, caplog):
    caplog.set_level(logging.INFO, logger="readyyet.request")

    await client.get("/api/health")

    assert _request_lines(caplog) == ["GET /api/health 200"]


async def test_request_log_never_contains_cookies_query_or_path_secrets(client, caplog):
    caplog.set_level(logging.DEBUG)

    await client.get(f"/api/health?code={SECRET}", headers={"Cookie": f"session={SECRET}"})
    await client.get(f"/api/claim/{SECRET}")

    assert _request_lines(caplog) == [
        "GET /api/health 200",
        "GET <unmatched> 404",
    ]
    # httpx is the test client, not the server: its own log line shows the URL.
    server_lines = [r.getMessage() for r in caplog.records if not r.name.startswith("httpx")]
    assert not any(SECRET in line for line in server_lines)


async def test_the_api_docs_are_logged_by_their_path(client, caplog):
    caplog.set_level(logging.INFO, logger="readyyet.request")

    await client.get("/docs")
    await client.get("/openapi.json")

    assert _request_lines(caplog) == ["GET /docs 200", "GET /openapi.json 200"]
