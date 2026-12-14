"""Demo data: one Market and its Vendors, with logins and Map pin positions.

Demo passwords come from the caller (the CLI reads DEMO_PASSWORD_VARIABLE) or
are generated here and returned so the CLI can print them. None are committed.

The reviewer Vendor is a sixth Vendor for hiring reviewers, kept apart from the
demo Vendors: its password is its own (the CLI reads REVIEWER_PASSWORD_VARIABLE)
and is never the demo password.
"""

import secrets
from dataclasses import dataclass

from readyyet.db import Database, Store
from readyyet.db.sql_file import SqlFileDatabase
from readyyet.passwords import ITERATIONS, hash_password

DEMO_MARKET = {
    "name": "寧夏夜市（示範）",
    "map_picture": "/map-demo.svg",
    "time_zone": "Asia/Taipei",
    "rollover_time": "05:00",
}

# The environment variables the CLI reads the passwords from.
DEMO_PASSWORD_VARIABLE = "READYYET_DEMO_PASSWORD"
REVIEWER_PASSWORD_VARIABLE = "READYYET_REVIEWER_PASSWORD"


@dataclass(frozen=True)
class DemoVendor:
    display_name: str
    login: str
    # Map pin position, as fractions of the Map picture.
    pin_x: float
    pin_y: float
    # The environment variable that sets this Vendor's password.
    password_variable: str = DEMO_PASSWORD_VARIABLE


DEMO_VENDORS = [
    DemoVendor("阿婆蚵仔煎", "oyster", 0.20, 0.30),
    DemoVendor("夜市雞排", "chicken", 0.45, 0.30),
    DemoVendor("古早味豆花", "douhua", 0.70, 0.30),
    DemoVendor("炭烤香腸", "sausage", 0.30, 0.70),
    DemoVendor("珍珠奶茶", "bubbletea", 0.65, 0.70),
]

REVIEWER_VENDOR = DemoVendor(
    "評審試用攤", "reviewer", 0.85, 0.70, password_variable=REVIEWER_PASSWORD_VARIABLE
)


@dataclass(frozen=True)
class SeededVendor:
    id: int
    display_name: str
    login: str
    password: str
    # Where the password came from: the variable named here if configured,
    # otherwise it was generated.
    password_variable: str
    password_configured: bool


@dataclass(frozen=True)
class SeedResult:
    market_id: int
    vendors: list[SeededVendor]


async def _hash(password: str, iterations: int | None) -> str:
    """Hash a seeded password; `iterations` lowers the cost in tests only."""
    return await hash_password(password, iterations=iterations or ITERATIONS)


async def seed_demo(
    db: Database,
    *,
    password: str | None = None,
    reviewer_password: str | None = None,
    iterations: int | None = None,
) -> SeedResult:
    """Reset the database and fill it with the demo Market, its Vendors and,
    last, the reviewer Vendor.

    With `password`, every demo Vendor gets it; otherwise each gets a random one.
    The reviewer Vendor gets `reviewer_password`, or else a random one.
    """
    store = Store(db)
    await store.reset_schema()
    market_id = await store.add_market(**DEMO_MARKET)
    configured = {DEMO_PASSWORD_VARIABLE: password, REVIEWER_PASSWORD_VARIABLE: reviewer_password}
    vendors = []
    for vendor in [*DEMO_VENDORS, REVIEWER_VENDOR]:
        configured_password = configured[vendor.password_variable]
        vendor_password = configured_password or secrets.token_urlsafe(9)
        vendor_id = await store.add_vendor(
            market_id=market_id,
            display_name=vendor.display_name,
            login=vendor.login,
            password_hash=await _hash(vendor_password, iterations),
            pin_x=vendor.pin_x,
            pin_y=vendor.pin_y,
        )
        vendors.append(
            SeededVendor(
                vendor_id,
                vendor.display_name,
                vendor.login,
                vendor_password,
                password_variable=vendor.password_variable,
                password_configured=bool(configured_password),
            )
        )
    return SeedResult(market_id=market_id, vendors=vendors)


@dataclass(frozen=True)
class SeedSql:
    sql: str
    vendors: list[SeededVendor]


async def seed_sql(
    *,
    password: str | None = None,
    reviewer_password: str | None = None,
    iterations: int | None = None,
) -> SeedSql:
    """The same seed as `seed_demo`, as a SQL file for `wrangler d1 execute --file`.
    It drops and recreates every table first."""
    recorder = SqlFileDatabase()
    result = await seed_demo(
        recorder, password=password, reviewer_password=reviewer_password, iterations=iterations
    )
    return SeedSql(sql=recorder.sql, vendors=result.vendors)


async def reviewer_vendor_sql(password: str, *, iterations: int | None = None) -> str:
    """SQL that adds the reviewer Vendor and its Map pin to an already seeded
    database, in the demo Market, or resets its password if it is there. Nothing
    is dropped and no other row is touched; the password is written only as its hash."""
    recorder = SqlFileDatabase()
    await Store(recorder).add_vendor_or_reset_password(
        market_name=DEMO_MARKET["name"],
        display_name=REVIEWER_VENDOR.display_name,
        login=REVIEWER_VENDOR.login,
        password_hash=await _hash(password, iterations),
        pin_x=REVIEWER_VENDOR.pin_x,
        pin_y=REVIEWER_VENDOR.pin_y,
    )
    return recorder.sql
