"""
AISM — Database connection & lifecycle helpers (async SQLite via aiosqlite).
"""

from __future__ import annotations

import aiosqlite
import logging
from pathlib import Path

from app.config import get_settings

logger = logging.getLogger("aism.database")

# Module-level connection holder
_db: aiosqlite.Connection | None = None


async def get_db() -> aiosqlite.Connection:
    """Return the active database connection (created on first call)."""
    global _db
    if _db is None:
        await init_db()
    assert _db is not None
    return _db


async def init_db() -> None:
    """Open the SQLite connection and create tables if they don't exist."""
    global _db
    settings = get_settings()
    db_path = settings.db_path
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    logger.info("Opening database: %s", db_path)
    _db = await aiosqlite.connect(db_path)
    _db.row_factory = aiosqlite.Row  # dict-like access

    # Enable WAL mode for better concurrent read performance
    await _db.execute("PRAGMA journal_mode=WAL")
    await _db.execute("PRAGMA foreign_keys=ON")

    await _db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            phone_number    TEXT    NOT NULL UNIQUE,
            display_name    TEXT    DEFAULT NULL,
            is_blocked      INTEGER DEFAULT 0,
            created_at      TEXT    DEFAULT (datetime('now')),
            updated_at      TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS messages (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id         INTEGER NOT NULL,
            direction       TEXT    NOT NULL CHECK(direction IN ('inbound', 'outbound')),
            body            TEXT    NOT NULL,
            twilio_sid      TEXT    DEFAULT NULL,
            token_count     INTEGER DEFAULT 0,
            created_at      TEXT    DEFAULT (datetime('now')),
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE INDEX IF NOT EXISTS idx_messages_user_id
            ON messages(user_id);
        CREATE INDEX IF NOT EXISTS idx_messages_created_at
            ON messages(created_at);
        CREATE INDEX IF NOT EXISTS idx_users_phone
            ON users(phone_number);
        """
    )
    await _db.commit()
    logger.info("Database initialized successfully")


async def close_db() -> None:
    """Gracefully close the database connection."""
    global _db
    if _db is not None:
        await _db.close()
        _db = None
        logger.info("Database connection closed")
