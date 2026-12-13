"""Shared pytest fixtures.

Every test gets a new SQLite database file, with the schema and the demo seed
applied, and an HTTP client pointed at an app that uses it. Tests talk to the
app only over HTTP and assert only on what a client can see.
"""

from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI

from readyyet.app import create_app
from readyyet.config import Settings
from readyyet.db.sqlite import SqliteDatabase
from readyyet.seed import SeedResult, seed_demo

DEMO_PASSWORD = "test-demo-password"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    static_dir = tmp_path / "static"
    static_dir.mkdir()
    (static_dir / "index.html").write_text("<!doctype html><title>ReadyYet</title>")
    return Settings(
        db_path=tmp_path / "test.db",
        static_dir=static_dir,
        secret_key="test-secret-key",
        secure_cookies=False,
    )


@pytest.fixture
async def db(settings: Settings) -> AsyncIterator[SqliteDatabase]:
    database = await SqliteDatabase.open(settings.db_path)
    try:
        yield database
    finally:
        await database.close()


@pytest.fixture
async def seeded(db: SqliteDatabase) -> SeedResult:
    """The demo Market and Vendors; `seeded.vendors[i].login/password` sign in."""
    return await seed_demo(db, password=DEMO_PASSWORD, iterations=1_000)


@pytest.fixture
def app(settings: Settings, db: SqliteDatabase, seeded: SeedResult) -> FastAPI:
    return create_app(settings, db=db)


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as c:
        yield c
