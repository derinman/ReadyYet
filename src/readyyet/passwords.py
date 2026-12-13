"""Vendor password hashing: PBKDF2-SHA256 from the standard library, with a
per-password salt, so the same code runs on Cloudflare Python Workers.

Stored format: `pbkdf2_sha256$<iterations>$<salt b64>$<hash b64>`.
"""

import base64
import hashlib
import secrets

ITERATIONS = 600_000


def hash_password(password: str, *, iterations: int = ITERATIONS) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    b64 = lambda b: base64.b64encode(b).decode()  # noqa: E731
    return f"pbkdf2_sha256${iterations}${b64(salt)}${b64(digest)}"
