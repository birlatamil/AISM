"""
AISM — AI SMS Platform
======================

FastAPI application factory & entrypoint.
Receives SMS via Twilio → generates replies with a local Mistral 7B model via Ollama.
"""

from __future__ import annotations

import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import init_db, close_db
from app.routes import sms_router, health_router


# ── Logging Setup ─────────────────────────────────────────────────────────────

def _setup_logging() -> None:
    """Configure structured logging for the entire application."""
    settings = get_settings()
    log_format = (
        "%(asctime)s | %(levelname)-8s | %(name)-28s | %(message)s"
    )
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format=log_format,
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
        force=True,
    )
    # Quieten noisy libraries
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)


_setup_logging()
logger = logging.getLogger("aism.main")


# ── Application Lifecycle ─────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown hooks."""
    settings = get_settings()
    logger.info("=" * 60)
    logger.info("  AISM — AI SMS Platform starting")
    logger.info("  Model  : %s via Ollama", settings.ollama_model)
    logger.info("  Ollama : %s", settings.ollama_base_url)
    logger.info("  DB     : %s", settings.database_url)
    logger.info("=" * 60)

    # Initialize database
    await init_db()

    # Check Ollama connectivity
    from app.services.ollama_service import check_ollama_health
    if await check_ollama_health():
        logger.info("[OK] Ollama is reachable")
    else:
        logger.warning(
            "[!!] Ollama is NOT reachable at %s -- "
            "make sure 'ollama serve' is running and the mistral model is pulled",
            settings.ollama_base_url,
        )

    yield  # ── Application is running ──

    # Shutdown
    await close_db()
    logger.info("AISM shutdown complete")


# ── FastAPI App ───────────────────────────────────────────────────────────────

app = FastAPI(
    title="AISM — AI SMS Platform",
    description=(
        "SMS-to-AI platform powered by a locally hosted Mistral 7B model. "
        "Receives SMS via Twilio, generates intelligent replies using Ollama, "
        "and sends responses back — all running on your own hardware."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow the optional Vercel dashboard to connect
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Lock this down in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Register Routes ───────────────────────────────────────────────────────────
app.include_router(sms_router)
app.include_router(health_router)


@app.get("/")
async def root():
    """Landing page / API info."""
    return {
        "name": "AISM — AI SMS Platform",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
        "health": "/health",
        "webhook": "POST /sms/webhook",
    }
