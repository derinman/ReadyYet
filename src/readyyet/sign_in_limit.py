"""The sign-in limit: stops guessing Vendor passwords.

Each login may fail to sign in at most `SIGN_INS.threshold` times from one
client address per fixed `SIGN_INS.window`. Only failed sign-ins count; a
successful one neither counts nor resets the count. Once over the limit, every
sign-in for that login from that address gets 429 until the window ends, even
with the right password, so a guesser cannot learn they found it. The check
runs before the password check, so a refused attempt costs no PBKDF2.

The key is the address plus the login, exactly as sign-in looks the login up.
Keying on the login alone would let anyone lock a Vendor out during a Market;
keying on the address alone would let one phone on the Market's Wi-Fi block
every Vendor there. A Vendor already signed in keeps their session.

The counting, the address rule and the storage are the shared failed-attempts
mechanism (failed_attempts.py), which needs the same window as the Claim limit.
"""

from datetime import timedelta

from readyyet.failed_attempts import FailedAttemptLimit

SIGN_INS = FailedAttemptLimit(
    prefix="sign-in",
    threshold=5,
    window=timedelta(minutes=10),
    code="too_many_sign_ins",
    message="Too many sign-in attempts. Please wait a few minutes and try again.",
)
