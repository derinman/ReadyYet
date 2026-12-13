"""The FastAPI app: API routers under /api, and the built front end everywhere else."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from readyyet.config import Settings
from readyyet.db import Database
from readyyet.db.sqlite import SqliteDatabase
from readyyet.errors import install_error_handlers, install_error_schema
from readyyet.frontend import frontend_fallback
from readyyet.logging import RequestLogMiddleware
from readyyet.routers import boards, health, tickets, vendor_auth


def create_app(settings: Settings, db: Database | None = None) -> FastAPI:
    """Build the app. Pass `db` to use an open database (tests do); otherwise the
    app opens the SQLite file at `settings.db_path` on startup."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if db is not None:
            yield
            return
        sqlite = await SqliteDatabase.open(settings.db_path)
        app.state.db = sqlite
        try:
            yield
        finally:
            await sqlite.close()

    app = FastAPI(title="ReadyYet 好了沒", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    if db is not None:
        app.state.db = db

    app.add_middleware(RequestLogMiddleware)
    install_error_handlers(app)
    install_error_schema(app)
    app.include_router(health.router)
    app.include_router(vendor_auth.router)
    app.include_router(tickets.router)
    app.include_router(boards.router)

    app.router.default = frontend_fallback(settings.static_dir)
    return app
