"""The Claim limit: slows down guessing Claim codes.

Each client address may send at most `CLAIMS.threshold` unknown Claim codes per
fixed `CLAIMS.window`. Only unknown codes count, so Customers sharing one
address (a carrier's NAT, the Market's Wi-Fi) Claiming real Tickets do not use
it up. But once an address is over the limit, every Claim from it, even with a
valid code, gets 429 until the window ends: letting valid codes through would
let a guesser keep guessing. So a guesser on a shared address also blocks the
honest Customers there for the rest of the window.

The counting, the address rule and the storage are the shared failed-attempts
mechanism (failed_attempts.py).
"""

from datetime import timedelta

from readyyet.failed_attempts import FailedAttemptLimit

CLAIMS = FailedAttemptLimit(
    prefix="claim-ip",
    threshold=10,
    window=timedelta(minutes=10),
    code="too_many_claims",
    message="Too many Claim attempts. Please wait a few minutes and try again.",
)
