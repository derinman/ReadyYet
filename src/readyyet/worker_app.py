"""The app as a Cloudflare Python Worker: the same FastAPI app, on D1.

Bindings and secrets (`env`) exist only per request, in the ASGI scope, while
module top-level code runs once and is snapshotted. So the app is built at
import with placeholder settings, and the first request fills in the real
settings and the D1 adapter from `env`:

- `env.DB`: the D1 binding.
- `env.READYYET_SECRET_KEY`: Worker secret keying token hashes (`wrangler
  secret put`), the same name as the local app's environment variable.
- `env.READYYET_SECURE_COOKIES`: "1" marks cookies Secure (a var in
  wrangler.jsonc; `.dev.vars` sets "0" for `wrangler dev`, which serves plain http).

Every request reaches the Worker through Cloudflare, so `behind_cloudflare` is
on: the attempt limits (Claim and sign-in) trust Cloudflare's `CF-Connecting-IP` header.

The front end is not served from here: Workers Static Assets serve
frontend/dist, and only /api/*, /docs and /openapi.json reach this app.
"""

from pathlib import Path
from typing import Any

from fastapi import FastAPI
from starlette.types import Receive, Scope, Send

from readyyet.app import create_app
from readyyet.config import Settings
from readyyet.db.d1 import D1Database

_UNSET = Path("/nonexistent")


def settings_from_env(env: Any) -> Settings:
    secret_key = getattr(env, "READYYET_SECRET_KEY", None)
    if not secret_key:
        raise RuntimeError(
            "READYYET_SECRET_KEY is not set: run `wrangler secret put READYYET_SECRET_KEY`"
        )
    return Settings(
        db_path=_UNSET,
        static_dir=_UNSET,
        secret_key=str(secret_key),
        secure_cookies=str(getattr(env, "READYYET_SECURE_COOKIES", None) or "0") == "1",
        behind_cloudflare=True,
    )


class WorkerApp:
    def __init__(self) -> None:
        placeholder = Settings(
            db_path=_UNSET, static_dir=_UNSET, secret_key="", secure_cookies=False
        )
        self.app: FastAPI = create_app(placeholder, db=_NotConnected())
        self._ready = False

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not self._ready and scope["type"] == "http":
            env = scope["env"]
            # Bindings and secrets stay the same for the life of the isolate.
            self.app.state.settings = settings_from_env(env)
            self.app.state.db = D1Database(env.DB)
            self._ready = True
        await self.app(scope, receive, send)


class _NotConnected:
    async def execute(self, sql, params=()):
        raise RuntimeError("no request has configured the database yet")

    fetch_one = fetch_all = execute


def create_worker_app() -> WorkerApp:
    return WorkerApp()
