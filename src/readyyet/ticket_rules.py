"""Ticket rules: pure functions, no I/O. The one place these rules live.

- Market day: which day a moment belongs to, given the Market's time zone and
  rollover time, so a night market running past midnight stays on one day.
- Number allocation: the next number for a Vendor on a Market day.
- The state machine: which moves are allowed.
"""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

MAX_NUMBER = 999

WAITING = "waiting"
READY = "ready"
COLLECTED = "collected"
CANCELLED = "cancelled"
STATES = (WAITING, READY, COLLECTED, CANCELLED)
LIVE_STATES = (WAITING, READY)

# (from, to) -> whether the Ticket must already be Claimed. Any pair not listed
# is refused, including every move out of collected or cancelled.
MOVES: dict[tuple[str, str], bool] = {
    (WAITING, READY): True,
    (READY, COLLECTED): False,
    (WAITING, CANCELLED): False,
    (READY, CANCELLED): False,
}


def can_move(current: str, target: str, *, claimed: bool) -> bool:
    """Whether a Ticket in `current` state may move to `target`."""
    needs_claim = MOVES.get((current, target))
    if needs_claim is None:
        return False
    return claimed or not needs_claim


def market_day(moment: datetime, time_zone: str, rollover: str) -> date:
    """The Market day of `moment` (timezone-aware): the local date after
    subtracting the rollover time ("HH:MM"), so 00:30 belongs to the day before."""
    rollover_time = time.fromisoformat(rollover)
    local = moment.astimezone(ZoneInfo(time_zone))
    shift = timedelta(hours=rollover_time.hour, minutes=rollover_time.minute)
    return (local - shift).date()


def next_number(live: set[int], last: int | None) -> int | None:
    """The number after `last` (the last one issued today, in any state),
    counting up, starting again at 1 after 999, and skipping numbers in `live`.
    None when all 999 numbers are live."""
    start = 0 if last is None else last
    for step in range(1, MAX_NUMBER + 1):
        candidate = (start + step - 1) % MAX_NUMBER + 1
        if candidate not in live:
            return candidate
    return None
