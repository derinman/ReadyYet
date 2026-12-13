"""Settings read from the environment. Secrets never live in code or the repo."""

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    db_path: Path
    static_dir: Path
    secret_key: str
    secure_cookies: bool
    # True only when every request comes through Cloudflare (the Worker sets it):
    # then Cloudflare's CF-Connecting-IP header is the client's address. Anywhere
    # else a client can send that header itself, so it is ignored.
    behind_cloudflare: bool = False

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            db_path=Path(os.environ.get("READYYET_DB_PATH", REPO_ROOT / "readyyet.db")),
            static_dir=Path(
                os.environ.get("READYYET_STATIC_DIR", REPO_ROOT / "frontend" / "dist")
            ),
            # Without a configured key, a random one is used: sessions then end
            # when the server restarts, which is fine for local use.
            secret_key=os.environ.get("READYYET_SECRET_KEY") or secrets.token_urlsafe(32),
            secure_cookies=os.environ.get("READYYET_SECURE_COOKIES", "0") == "1",
            behind_cloudflare=os.environ.get("READYYET_BEHIND_CLOUDFLARE", "0") == "1",
        )
