"""Command-line entry points: `uv run serve`, `uv run seed`, `uv run seed-d1` and
`uv run seed-reviewer`."""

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
    passwords = _seed_passwords()

    async def run():
        db = await SqliteDatabase.open(settings.db_path)
        try:
            return await seed_demo(db, **passwords)
        finally:
            await db.close()

    result = asyncio.run(run())
    print(f"Seeded {settings.db_path}: Market {result.market_id}, {len(result.vendors)} Vendors")
    _print_logins(result.vendors)


def _seed_passwords() -> dict[str, str | None]:
    """The seed's passwords from the environment; None means generate one."""
    from readyyet.seed import DEMO_PASSWORD_VARIABLE, REVIEWER_PASSWORD_VARIABLE

    return {
        "password": os.environ.get(DEMO_PASSWORD_VARIABLE) or None,
        "reviewer_password": os.environ.get(REVIEWER_PASSWORD_VARIABLE) or None,
    }


def _print_logins(vendors) -> None:
    """Print each Vendor's login and its password: a generated password itself,
    a configured one only by the name of its environment variable."""
    for vendor in vendors:
        shown = f"({vendor.password_variable})" if vendor.password_configured else vendor.password
        print(f"  {vendor.display_name:<8}  login: {vendor.login:<10}  password: {shown}")


def seed_d1() -> None:
    """Write the demo seed as SQL for D1: `uv run seed-d1 [file]` (default
    seed-d1.sql, gitignored), then `wrangler d1 execute readyyet --file <file>`."""
    import sys
    from pathlib import Path

    from readyyet.seed import seed_sql

    path = Path(sys.argv[1] if len(sys.argv) > 1 else "seed-d1.sql")
    passwords = _seed_passwords()
    seed = asyncio.run(seed_sql(**passwords))
    path.write_text(seed.sql, encoding="utf-8")
    print(f"Wrote {path}: drops and recreates every table, then the demo Market and Vendors")
    _print_logins(seed.vendors)


def seed_reviewer() -> None:
    """Print SQL that adds the reviewer Vendor 評審試用攤 (login `reviewer`) and its
    Map pin to a database that is already seeded, or resets its password if it is
    there. It never reseeds: no table is dropped and no other row changes.

    The password comes from READYYET_REVIEWER_PASSWORD and is never generated.
    Only the SQL goes to stdout, so it can be piped into D1:

        READYYET_REVIEWER_PASSWORD=... uv run seed-reviewer > reviewer.sql
        uvx --from workers-py pywrangler d1 execute readyyet --remote --file reviewer.sql

    (or `--local` for the local D1). Messages go to stderr; neither stream shows
    the password, only its hash in the SQL.
    """
    import sys

    from readyyet.seed import REVIEWER_PASSWORD_VARIABLE, REVIEWER_VENDOR, reviewer_vendor_sql

    password = os.environ.get(REVIEWER_PASSWORD_VARIABLE)
    if not password:
        print(
            f"{REVIEWER_PASSWORD_VARIABLE} is not set: set it to the reviewer's password.",
            file=sys.stderr,
        )
        raise SystemExit(1)
    sys.stdout.write(asyncio.run(reviewer_vendor_sql(password)))
    print(
        f"SQL for {REVIEWER_VENDOR.display_name}: adds it, or resets its password\n"
        f"  {REVIEWER_VENDOR.display_name:<8}  login: {REVIEWER_VENDOR.login:<10}  "
        f"password: ({REVIEWER_PASSWORD_VARIABLE})",
        file=sys.stderr,
    )
