"""Demo data: one Market and its Vendors, with logins and Map pin positions.

Demo passwords come from the caller (the CLI reads READYYET_DEMO_PASSWORD) or
are generated here and returned so the CLI can print them. None are committed.

The reviewer Vendor is a sixth Vendor for hiring reviewers, kept apart from the
demo Vendors: its password is its own (the CLI reads READYYET_REVIEWER_PASSWORD)
and is never the demo password.
"""

import secrets
from dataclasses import dataclass

from readyyet.db import Database, Store
from readyyet.db.sql_file import SqlFileDatabase
from readyyet.passwords import hash_password

DEMO_MARKET = {
    "name": "寧夏夜市（示範）",
    "map_picture": "/map-demo.svg",
    "time_zone": "Asia/Taipei",
    "rollover_time": "05:00",
}

# (display name, login, pin x, pin y): pins are fractions of the Map picture.
DEMO_VENDORS = [
    ("阿婆蚵仔煎", "oyster", 0.20, 0.30),
    ("夜市雞排", "chicken", 0.45, 0.30),
    ("古早味豆花", "douhua", 0.70, 0.30),
    ("炭烤香腸", "sausage", 0.30, 0.70),
    ("珍珠奶茶", "bubbletea", 0.65, 0.70),
]

REVIEWER_VENDOR = ("評審試用攤", "reviewer", 0.85, 0.70)


@dataclass(frozen=True)
class SeededVendor:
    id: int
    display_name: str
    login: str
    password: str


@dataclass(frozen=True)
class SeedResult:
    market_id: int
    vendors: list[SeededVendor]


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
    vendors = []
    for display_name, login, pin_x, pin_y in [*DEMO_VENDORS, REVIEWER_VENDOR]:
        given = reviewer_password if login == REVIEWER_VENDOR[1] else password
        vendor_password = given or secrets.token_urlsafe(9)
        kwargs = {"iterations": iterations} if iterations else {}
        vendor_id = await store.add_vendor(
            market_id=market_id,
            display_name=display_name,
            login=login,
            password_hash=await hash_password(vendor_password, **kwargs),
            pin_x=pin_x,
            pin_y=pin_y,
        )
        vendors.append(SeededVendor(vendor_id, display_name, login, vendor_password))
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
