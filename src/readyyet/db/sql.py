"""Every SQL statement ReadyYet runs, in the SQLite dialect shared by SQLite and D1.

Never format values into these strings: bind them as `?` parameters.
"""

DROP_TABLES = [
    "DROP TABLE IF EXISTS claim_attempts",
    "DROP TABLE IF EXISTS vendor_sessions",
    "DROP TABLE IF EXISTS tickets",
    "DROP TABLE IF EXISTS boards",
    "DROP TABLE IF EXISTS vendors",
    "DROP TABLE IF EXISTS markets",
]

CREATE_TABLES = [
    """
    CREATE TABLE IF NOT EXISTS markets (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        map_picture TEXT NOT NULL,
        time_zone TEXT NOT NULL DEFAULT 'Asia/Taipei',
        rollover_time TEXT NOT NULL DEFAULT '05:00'
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS vendors (
        id INTEGER PRIMARY KEY,
        market_id INTEGER NOT NULL REFERENCES markets(id),
        display_name TEXT NOT NULL,
        login TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        pin_x REAL NOT NULL CHECK (pin_x BETWEEN 0 AND 1),
        pin_y REAL NOT NULL CHECK (pin_y BETWEEN 0 AND 1)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS boards (
        id INTEGER PRIMARY KEY,
        market_id INTEGER NOT NULL REFERENCES markets(id),
        token_hash TEXT NOT NULL UNIQUE,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS tickets (
        id INTEGER PRIMARY KEY,
        vendor_id INTEGER NOT NULL REFERENCES vendors(id),
        market_day TEXT NOT NULL,
        number INTEGER NOT NULL CHECK (number BETWEEN 1 AND 999),
        state TEXT NOT NULL CHECK (state IN ('waiting', 'ready', 'collected', 'cancelled')),
        claim_code_hash TEXT NOT NULL UNIQUE,
        board_id INTEGER REFERENCES boards(id),
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    # Last line of defence: no two live (waiting or ready) Tickets of one Vendor
    # share a number on the same Market day.
    """
    CREATE UNIQUE INDEX IF NOT EXISTS tickets_live_number
        ON tickets (vendor_id, market_day, number)
        WHERE state IN ('waiting', 'ready')
    """,
    """
    CREATE TABLE IF NOT EXISTS vendor_sessions (
        token_hash TEXT PRIMARY KEY,
        vendor_id INTEGER NOT NULL REFERENCES vendors(id),
        expires_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS claim_attempts (
        key TEXT NOT NULL,
        window_start TEXT NOT NULL,
        count INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (key, window_start)
    )
    """,
]

PING = "SELECT 1 AS ok"

INSERT_MARKET = """
    INSERT INTO markets (name, map_picture, time_zone, rollover_time)
    VALUES (?, ?, ?, ?)
    RETURNING id
"""

INSERT_VENDOR = """
    INSERT INTO vendors (market_id, display_name, login, password_hash, pin_x, pin_y)
    VALUES (?, ?, ?, ?, ?, ?)
    RETURNING id
"""

SELECT_VENDOR_BY_LOGIN = """
    SELECT id, market_id, display_name, password_hash FROM vendors WHERE login = ?
"""

INSERT_VENDOR_SESSION = """
    INSERT INTO vendor_sessions (token_hash, vendor_id, expires_at) VALUES (?, ?, ?)
"""

# Times are UTC ISO-8601 strings of one fixed format, so text comparison orders them.
SELECT_SESSION_VENDOR = """
    SELECT v.id, v.market_id, v.display_name
    FROM vendor_sessions s JOIN vendors v ON v.id = s.vendor_id
    WHERE s.token_hash = ? AND s.expires_at > ?
"""

DELETE_VENDOR_SESSION = "DELETE FROM vendor_sessions WHERE token_hash = ?"
