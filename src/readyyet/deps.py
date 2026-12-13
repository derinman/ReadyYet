"""FastAPI dependencies shared by routers."""

from datetime import UTC, datetime
from typing import Annotated, Protocol

from fastapi import Depends, Request

from readyyet.db import Store


def get_store(request: Request) -> Store:
    return Store(request.app.state.db)


StoreDep = Annotated[Store, Depends(get_store)]


class Clock(Protocol):
    def now(self) -> datetime:
        """The current moment, timezone-aware."""
        ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


_SYSTEM_CLOCK = SystemClock()


def get_clock() -> Clock:
    """The clock routes read the time from. Tests swap it through
    `app.dependency_overrides[get_clock]` to control the Market day."""
    return _SYSTEM_CLOCK
