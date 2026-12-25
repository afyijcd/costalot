"""SQLite-opslag. Eén bestand plus een map met foto's, geen aparte databaseserver nodig."""
import os
import sqlite3
import threading
import time
from contextlib import contextmanager

DATA_DIR = os.environ.get("DATA_DIR", os.path.join(os.path.dirname(__file__), "..", "data"))

_lock = threading.RLock()
_conn: sqlite3.Connection | None = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS persons (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    name      TEXT NOT NULL DEFAULT '',
    phone     TEXT UNIQUE,                       -- internationaal, alleen cijfers (316...)
    is_admin  INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS sessions (
    hash       TEXT PRIMARY KEY,
    person_id  INTEGER NOT NULL REFERENCES persons(id) ON DELETE CASCADE,
    created    REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS holidays (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    start      TEXT NOT NULL,
    end        TEXT NOT NULL,
    created    REAL NOT NULL,
    closed_at  REAL,
    wipe_on    TEXT,                             -- datum waarop alles wordt gewist
    theme      TEXT NOT NULL DEFAULT 'standaard'
);
CREATE TABLE IF NOT EXISTS members (
    holiday_id  INTEGER NOT NULL REFERENCES holidays(id) ON DELETE CASCADE,
    person_id   INTEGER NOT NULL REFERENCES persons(id) ON DELETE CASCADE,
    token       TEXT NOT NULL UNIQUE,            -- eigen link; blijft werken, dus moet leesbaar blijven
    invited_at  REAL,
    joined_at   REAL,
    seen_final  INTEGER NOT NULL DEFAULT 0,
    notified_at REAL,
    PRIMARY KEY (holiday_id, person_id)
);
CREATE TABLE IF NOT EXISTS items (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    holiday_id  INTEGER NOT NULL REFERENCES holidays(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    key         TEXT NOT NULL,
    qty         TEXT NOT NULL DEFAULT '',
    note        TEXT NOT NULL DEFAULT '',
    category    TEXT,
    added_by    INTEGER REFERENCES persons(id) ON DELETE SET NULL,
    added_at    REAL NOT NULL,
    checked_by  INTEGER REFERENCES persons(id) ON DELETE SET NULL,
    checked_at  REAL
);
CREATE INDEX IF NOT EXISTS idx_items ON items(holiday_id, key);
CREATE TABLE IF NOT EXISTS photos (
    id          TEXT PRIMARY KEY,
    holiday_id  INTEGER NOT NULL REFERENCES holidays(id) ON DELETE CASCADE,
    person_id   INTEGER REFERENCES persons(id) ON DELETE SET NULL,
    created     REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS expenses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    holiday_id  INTEGER NOT NULL REFERENCES holidays(id) ON DELETE CASCADE,
    payer       INTEGER NOT NULL REFERENCES persons(id),
    creator     INTEGER REFERENCES persons(id) ON DELETE SET NULL,
    shop        TEXT NOT NULL DEFAULT '',
    cents       INTEGER NOT NULL,
    date        TEXT NOT NULL,
    photo       TEXT REFERENCES photos(id) ON DELETE SET NULL,
    created     REAL NOT NULL,
    mode        TEXT NOT NULL DEFAULT 'equal'    -- equal, parts (breuken) of euro
);
CREATE INDEX IF NOT EXISTS idx_expenses ON expenses(holiday_id);
CREATE TABLE IF NOT EXISTS shares (
    expense_id  INTEGER NOT NULL REFERENCES expenses(id) ON DELETE CASCADE,
    person_id   INTEGER NOT NULL REFERENCES persons(id),
    value       INTEGER,                         -- parts: aantal delen; euro: centen, leeg = deelt de rest
    PRIMARY KEY (expense_id, person_id)
);
CREATE TABLE IF NOT EXISTS payments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    holiday_id  INTEGER NOT NULL REFERENCES holidays(id) ON DELETE CASCADE,
    debtor      INTEGER NOT NULL REFERENCES persons(id),
    creditor    INTEGER NOT NULL REFERENCES persons(id),
    cents       INTEGER NOT NULL,
    link        TEXT NOT NULL DEFAULT '',
    opened_at   REAL,
    paid_at     REAL
);
CREATE TABLE IF NOT EXISTS barcodes (
    gtin      TEXT PRIMARY KEY,
    name      TEXT NOT NULL,
    category  TEXT,
    fetched   REAL NOT NULL
);
"""


def photo_dir() -> str:
    return os.path.join(DATA_DIR, "photos")


def connect() -> sqlite3.Connection:
    global _conn
    with _lock:
        if _conn is None:
            os.makedirs(photo_dir(), exist_ok=True)
            _conn = sqlite3.connect(os.path.join(DATA_DIR, "costalot.db"), check_same_thread=False,
                                    isolation_level=None)
            _conn.row_factory = sqlite3.Row
            _conn.execute("PRAGMA journal_mode=WAL")
            _conn.execute("PRAGMA foreign_keys=ON")
            _conn.execute("PRAGMA secure_delete=ON")  # gewist is echt weg uit het bestand
            _conn.executescript(SCHEMA)
            # Oudere databases krijgen de nieuwe kolommen erbij
            for table, col, kind in (("expenses", "mode", "TEXT NOT NULL DEFAULT 'equal'"), ("shares", "value", "INTEGER"),
                                     ("holidays", "theme", "TEXT NOT NULL DEFAULT 'standaard'")):
                if col not in {r["name"] for r in _conn.execute(f"PRAGMA table_info({table})")}:
                    _conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {kind}")
        return _conn


def reset_for_tests(path: str):
    global _conn, DATA_DIR
    with _lock:
        if _conn is not None:
            _conn.close()
        _conn = None
        DATA_DIR = path


@contextmanager
def tx():
    """Alles of niets, en niemand ertussen."""
    with _lock:
        c = connect()
        if c.in_transaction:  # al binnen een transactie
            yield c
            return
        c.execute("BEGIN IMMEDIATE")
        try:
            yield c
        except BaseException:
            c.execute("ROLLBACK")
            raise
        c.execute("COMMIT")


def q(sql: str, args=()) -> list[dict]:
    with _lock:
        return [dict(r) for r in connect().execute(sql, args).fetchall()]


def one(sql: str, args=()) -> dict | None:
    rows = q(sql, args)
    return rows[0] if rows else None


def run(sql: str, args=()) -> int:
    with _lock:
        return connect().execute(sql, args).lastrowid


def now() -> float:
    return time.time()
