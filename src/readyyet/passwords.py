"""Vendor password hashing: PBKDF2-SHA256 with a per-password salt.

This is the one place passwords are hashed and checked. The interface is async
because Cloudflare Python Workers have no `hashlib.pbkdf2_hmac`: there the
derivation must use WebCrypto (`crypto.subtle.deriveBits`), which is async and
gives the same bytes. `_derive` picks the backend once, at import.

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


async def _derive_hashlib(password: bytes, salt: bytes, iterations: int) -> bytes:
    return await asyncio.to_thread(hashlib.pbkdf2_hmac, "sha256", password, salt, iterations)


async def _derive_webcrypto(password: bytes, salt: bytes, iterations: int) -> bytes:
    """PBKDF2-SHA256 through the Workers runtime's WebCrypto (native, so it fits
    the free plan's 10 ms CPU limit). Same bytes as `hashlib.pbkdf2_hmac`."""
    from js import Object, Uint8Array, crypto  # only exists inside Pyodide
    from pyodide.ffi import to_js

    key = await crypto.subtle.importKey(
        "raw", to_js(password), "PBKDF2", False, to_js(["deriveBits"])
    )
    params = to_js(
        {"name": "PBKDF2", "hash": "SHA-256", "salt": to_js(salt), "iterations": iterations},
        dict_converter=Object.fromEntries,
    )
    bits = await crypto.subtle.deriveBits(params, key, 256)
    return bytes(Uint8Array.new(bits).to_py())


# Workers' Pyodide has no OpenSSL, hence no hashlib.pbkdf2_hmac.
_derive = _derive_hashlib if hasattr(hashlib, "pbkdf2_hmac") else _derive_webcrypto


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
