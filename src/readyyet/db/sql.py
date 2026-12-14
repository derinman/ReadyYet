"""Every SQL statement ReadyYet runs, in the SQLite dialect shared by SQLite and D1.

Never format values into these strings: bind them as `?` parameters.
"""

DROP_TABLES = [
    "DROP TABLE IF EXISTS failed_attempts",
    "DROP TABLE IF EXISTS claim_attempts",  # the old name of failed_attempts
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
    CREATE TABLE IF NOT EXISTS failed_attempts (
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

# Adds a Vendor to the Market with the given name, or, if the login is taken,
# changes only that Vendor's password hash. Touches no other row.
UPSERT_VENDOR_PASSWORD = """
    INSERT INTO vendors (market_id, display_name, login, password_hash, pin_x, pin_y)
    SELECT id, ?, ?, ?, ?, ? FROM markets WHERE name = ? ORDER BY id LIMIT 1
    ON CONFLICT (login) DO UPDATE SET password_hash = excluded.password_hash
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

SELECT_MARKET = """
    SELECT id, name, map_picture, time_zone, rollover_time FROM markets WHERE id = ?
"""

SELECT_LIVE_NUMBERS = """
    SELECT number FROM tickets
    WHERE vendor_id = ? AND market_day = ? AND state IN ('waiting', 'ready')
"""

# The last number issued to this Vendor on this Market day, in any state.
SELECT_LAST_NUMBER = """
    SELECT number FROM tickets
    WHERE vendor_id = ? AND market_day = ?
    ORDER BY id DESC LIMIT 1
"""

# Fails with a unique violation (index tickets_live_number) if another request
# took the same live number first; the caller then retries with the next one.
INSERT_TICKET = """
    INSERT INTO tickets
        (vendor_id, market_day, number, state, claim_code_hash, created_at, updated_at)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    RETURNING id, number, state, board_id, created_at
"""

# Newest first. `states` is bound as two parameters; pass the same state twice
# to filter by one.
SELECT_VENDOR_TICKETS = """
    SELECT id, number, state, board_id, created_at FROM tickets
    WHERE vendor_id = ? AND market_day = ? AND state IN (?, ?)
    ORDER BY id DESC
"""

# The Ticket a Claim code belongs to, with its Vendor's Market.
SELECT_TICKET_BY_CLAIM_CODE = """
    SELECT t.id, t.state, t.board_id, v.market_id
    FROM tickets t JOIN vendors v ON v.id = t.vendor_id
    WHERE t.claim_code_hash = ?
"""

INSERT_BOARD = """
    INSERT INTO boards (market_id, token_hash, created_at) VALUES (?, ?, ?)
    RETURNING id
"""

# A Board token works only in its own Market.
SELECT_BOARD = "SELECT id FROM boards WHERE token_hash = ? AND market_id = ?"

# The Claim itself: one conditional update, so of two Boards racing for one
# Ticket exactly one changes a row. Only an unclaimed Waiting Ticket can be Claimed.
CLAIM_TICKET = """
    UPDATE tickets SET board_id = ?, updated_at = ?
    WHERE id = ? AND board_id IS NULL AND state = 'waiting'
"""

# The Board's Tickets, each with its Vendor; newest first.
_BOARD_TICKET_COLUMNS = """
    SELECT t.id, t.number, t.state, t.vendor_id, v.display_name AS vendor_name
    FROM tickets t JOIN vendors v ON v.id = t.vendor_id
"""

SELECT_BOARD_TICKETS = _BOARD_TICKET_COLUMNS + " WHERE t.board_id = ? ORDER BY t.id DESC"

SELECT_BOARD_TICKET = _BOARD_TICKET_COLUMNS + " WHERE t.board_id = ? AND t.id = ?"

# One Ticket with its Vendor, to answer 404 or 403 and to decide a move.
SELECT_TICKET = """
    SELECT id, vendor_id, number, state, board_id, created_at FROM tickets WHERE id = ?
"""

# A move: one conditional update checking id, Vendor and current state, plus the
# Claim when the move needs one (bind 1 to require it, 0 not to). A move that lost
# a race to another changes no row and returns nothing.
MOVE_TICKET = """
    UPDATE tickets SET state = ?, updated_at = ?
    WHERE id = ? AND vendor_id = ? AND state = ? AND (? = 0 OR board_id IS NOT NULL)
    RETURNING id, number, state, board_id, created_at
"""

# Map pins for a Board: one per Vendor it holds a live (Waiting or Ready) Ticket from.
SELECT_BOARD_PINS = """
    SELECT DISTINCT v.id AS vendor_id, v.display_name AS vendor_name, v.pin_x AS x, v.pin_y AS y
    FROM tickets t JOIN vendors v ON v.id = t.vendor_id
    WHERE t.board_id = ? AND t.state IN ('waiting', 'ready')
    ORDER BY v.id
"""

# Attempt limits (failed_attempts.py): failed attempts per client key per window.
SELECT_FAILED_ATTEMPTS = """
    SELECT count FROM failed_attempts WHERE key = ? AND window_start = ?
"""

RECORD_FAILED_ATTEMPT = """
    INSERT INTO failed_attempts (key, window_start, count) VALUES (?, ?, 1)
    ON CONFLICT (key, window_start) DO UPDATE SET count = count + 1
"""

DELETE_OLD_FAILED_ATTEMPTS = "DELETE FROM failed_attempts WHERE window_start < ?"
