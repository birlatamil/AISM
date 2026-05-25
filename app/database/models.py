"""
AISM — Database CRUD operations (repository layer).
"""

from __future__ import annotations

import logging
from typing import Any

from app.database.db import get_db

logger = logging.getLogger("aism.database.models")


# ── User Operations ──────────────────────────────────────────────────────────


async def get_or_create_user(phone_number: str) -> dict[str, Any]:
    """
    Retrieve an existing user by phone number, or create a new one.
    Returns a dict with user fields.
    """
    db = await get_db()

    cursor = await db.execute(
        "SELECT * FROM users WHERE phone_number = ?", (phone_number,)
    )
    row = await cursor.fetchone()

    if row is not None:
        return dict(row)

    # Create new user
    cursor = await db.execute(
        "INSERT INTO users (phone_number) VALUES (?)", (phone_number,)
    )
    await db.commit()
    user_id = cursor.lastrowid
    logger.info("Created new user id=%d for phone=%s", user_id, phone_number)

    cursor = await db.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    row = await cursor.fetchone()
    return dict(row)


async def is_user_blocked(phone_number: str) -> bool:
    """Check if a phone number is blocked."""
    db = await get_db()
    cursor = await db.execute(
        "SELECT is_blocked FROM users WHERE phone_number = ?", (phone_number,)
    )
    row = await cursor.fetchone()
    if row is None:
        return False
    return bool(row["is_blocked"])


async def block_user(phone_number: str) -> None:
    """Block a phone number from using the service."""
    db = await get_db()
    await db.execute(
        "UPDATE users SET is_blocked = 1, updated_at = datetime('now') WHERE phone_number = ?",
        (phone_number,),
    )
    await db.commit()
    logger.info("Blocked user: %s", phone_number)


# ── Message Operations ───────────────────────────────────────────────────────


async def save_message(
    user_id: int,
    direction: str,
    body: str,
    twilio_sid: str | None = None,
    token_count: int = 0,
) -> int:
    """
    Persist a message to the database.
    direction: 'inbound' | 'outbound'
    Returns the new message id.
    """
    db = await get_db()
    cursor = await db.execute(
        """
        INSERT INTO messages (user_id, direction, body, twilio_sid, token_count)
        VALUES (?, ?, ?, ?, ?)
        """,
        (user_id, direction, body, twilio_sid, token_count),
    )
    await db.commit()
    msg_id = cursor.lastrowid
    logger.debug(
        "Saved %s message id=%d for user_id=%d", direction, msg_id, user_id
    )
    return msg_id


async def get_conversation_history(
    user_id: int, limit: int = 10
) -> list[dict[str, Any]]:
    """
    Fetch the most recent messages for a user (both directions),
    ordered oldest → newest so they can be used as context.
    """
    db = await get_db()
    cursor = await db.execute(
        """
        SELECT direction, body, created_at
        FROM messages
        WHERE user_id = ?
        ORDER BY created_at DESC
        LIMIT ?
        """,
        (user_id, limit),
    )
    rows = await cursor.fetchall()
    # Reverse so oldest is first (chronological order for LLM context)
    return [dict(r) for r in reversed(rows)]


async def get_message_count_since(user_id: int, since_iso: str) -> int:
    """Count messages sent by a user since a given ISO timestamp."""
    db = await get_db()
    cursor = await db.execute(
        """
        SELECT COUNT(*) as cnt FROM messages
        WHERE user_id = ? AND direction = 'inbound' AND created_at >= ?
        """,
        (user_id, since_iso),
    )
    row = await cursor.fetchone()
    return row["cnt"] if row else 0
