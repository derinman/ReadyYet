"""Vendor password hashing: PBKDF2-SHA256 with a per-password salt.

This is the one place passwords are hashed and checked. The interface is async
because Cloudflare Python Workers have no `hashlib.pbkdf2_hmac`: there the
derivation must use WebCrypto (`crypto.subtle.deriveBits`), which is async and
gives the same bytes. To swap the backend, replace `_derive` only.

Stored format: `pbkdf2_sha256$<iterations>$<salt b64>$<hash b64>`.
ITERATIONS is exactly 100,000: workerd rejects higher counts in production.
"""

import asyncio
import base64
import hashlib
import hmac
import secrets

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 100_000


async def _derive(password: bytes, salt: bytes, iterations: int) -> bytes:
    return await asyncio.to_thread(hashlib.pbkdf2_hmac, "sha256", password, salt, iterations)


async def hash_password(password: str, *, iterations: int = ITERATIONS) -> str:
    """Hash for storage. Leave `iterations` at the default outside tests."""
    salt = secrets.token_bytes(16)
    digest = await _derive(password.encode(), salt, iterations)
    b64 = lambda b: base64.b64encode(b).decode()  # noqa: E731
    return f"{ALGORITHM}${iterations}${b64(salt)}${b64(digest)}"


async def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt, expected = stored.split("$")
        if algorithm != ALGORITHM:
            return False
        digest = await _derive(password.encode(), base64.b64decode(salt), int(iterations))
    except ValueError:
        return False
    return hmac.compare_digest(digest, base64.b64decode(expected))
