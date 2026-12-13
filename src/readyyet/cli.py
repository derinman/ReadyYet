"""Command-line entry points: `uv run serve` and `uv run seed`."""

import asyncio
import logging
import os
import shutil
import subprocess

from readyyet.config import REPO_ROOT, Settings

FRONTEND_DIR = REPO_ROOT / "frontend"


def serve() -> None:
    """Build the front end, then serve it and the API on one address."""
    import uvicorn

    from readyyet.app import create_app

    settings = Settings.from_env()
    if os.environ.get("READYYET_SKIP_BUILD") != "1":
        _build_frontend()
    if not settings.db_path.exists():
        print(f"No database at {settings.db_path}. Run `uv run seed` first.")
        raise SystemExit(1)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    host = os.environ.get("READYYET_HOST", "127.0.0.1")
    port = int(os.environ.get("READYYET_PORT", "8000"))
    print(f"ReadyYet on http://{host}:{port}  (Swagger: http://{host}:{port}/docs)")
    # access_log=False: uvicorn's access log prints raw paths and queries, which
    # may carry Claim codes. RequestLogMiddleware logs the route template instead.
    uvicorn.run(create_app(settings), host=host, port=port, access_log=False)


def _build_frontend() -> None:
    npm = shutil.which("npm")
    if npm is None:
        print("npm not found: install Node.js 20+ to build the front end.")
        raise SystemExit(1)
    if not (FRONTEND_DIR / "node_modules").exists():
        subprocess.run([npm, "ci"], cwd=FRONTEND_DIR, check=True)
    subprocess.run([npm, "run", "build"], cwd=FRONTEND_DIR, check=True)


def seed() -> None:
    """Reset the database and create the demo Market and Vendors."""
    from readyyet.db.sqlite import SqliteDatabase
    from readyyet.seed import seed_demo

    settings = Settings.from_env()
    password = os.environ.get("READYYET_DEMO_PASSWORD") or None

    async def run():
        db = await SqliteDatabase.open(settings.db_path)
        try:
            return await seed_demo(db, password=password)
        finally:
            await db.close()

    result = asyncio.run(run())
    print(f"Seeded {settings.db_path}: Market {result.market_id}, {len(result.vendors)} Vendors")
    for vendor in result.vendors:
        shown = "(READYYET_DEMO_PASSWORD)" if password else vendor.password
        print(f"  {vendor.display_name:<8}  login: {vendor.login:<10}  password: {shown}")
