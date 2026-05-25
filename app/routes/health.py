"""
AISM — Health & diagnostics routes.
"""

from __future__ import annotations

import logging
from fastapi import APIRouter

from app.database.db import get_db
from app.services.ollama_service import check_ollama_health
from app.models.schemas import HealthResponse, StatsResponse

logger = logging.getLogger("aism.routes.health")

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """
    Check the health of all subsystems:
    - Database connectivity
    - Ollama reachability
    """
    # Database check
    db_status = "unknown"
    try:
        db = await get_db()
        await db.execute("SELECT 1")
        db_status = "ok"
    except Exception as exc:
        db_status = f"error: {exc}"
        logger.error("Health check — database error: %s", exc)

    # Ollama check
    ollama_ok = await check_ollama_health()
    ollama_status = "ok" if ollama_ok else "unreachable"

    overall = "ok" if (db_status == "ok" and ollama_ok) else "degraded"

    return HealthResponse(
        status=overall,
        ollama_status=ollama_status,
        database_status=db_status,
    )


@router.get("/stats", response_model=StatsResponse)
async def platform_stats() -> StatsResponse:
    """Return basic platform usage statistics."""
    try:
        db = await get_db()

        cursor = await db.execute("SELECT COUNT(*) as cnt FROM users")
        row = await cursor.fetchone()
        total_users = row["cnt"] if row else 0

        cursor = await db.execute("SELECT COUNT(*) as cnt FROM messages")
        row = await cursor.fetchone()
        total_messages = row["cnt"] if row else 0

        cursor = await db.execute(
            "SELECT COUNT(*) as cnt FROM messages WHERE direction = 'inbound'"
        )
        row = await cursor.fetchone()
        inbound = row["cnt"] if row else 0

        cursor = await db.execute(
            "SELECT COUNT(*) as cnt FROM messages WHERE direction = 'outbound'"
        )
        row = await cursor.fetchone()
        outbound = row["cnt"] if row else 0

        return StatsResponse(
            total_users=total_users,
            total_messages=total_messages,
            inbound_messages=inbound,
            outbound_messages=outbound,
        )
    except Exception:
        logger.exception("Error fetching stats")
        return StatsResponse()
