"""
AISM — SMS webhook route.

Handles incoming SMS from Twilio, orchestrates the full pipeline:
  validate → rate-limit → save inbound → get history → LLM → save outbound → reply
"""

from __future__ import annotations

import logging
from fastapi import APIRouter, Form, Response, HTTPException

from app.config import get_settings
from app.database.models import (
    get_or_create_user,
    is_user_blocked,
    save_message,
    get_conversation_history,
)
from app.services.ollama_service import generate_response
from app.services.twilio_service import send_sms
from app.services.rate_limiter import is_rate_limited

logger = logging.getLogger("aism.routes.sms")

router = APIRouter(prefix="/sms", tags=["SMS"])


def _twiml_response(message: str) -> Response:
    """
    Return a minimal TwiML XML response.
    Twilio expects this format from webhooks.
    """
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        f"<Message>{message}</Message>"
        "</Response>"
    )
    return Response(content=xml, media_type="application/xml")


@router.post("/webhook")
async def sms_webhook(
    From: str = Form(...),
    To: str = Form(...),
    Body: str = Form(...),
    MessageSid: str = Form(default=""),
    AccountSid: str = Form(default=""),
    NumMedia: str = Form(default="0"),
) -> Response:
    """
    Main Twilio SMS webhook endpoint.

    Twilio sends a form-encoded POST with sender info and message body.
    We process it through the local LLM and return a TwiML response.
    """
    sender = From
    message_body = Body.strip()

    logger.info(
        "Incoming SMS from=%s  body=%r  sid=%s",
        sender, message_body[:50], MessageSid,
    )

    # ── Validation ────────────────────────────
    if not message_body:
        logger.warning("Empty message from %s", sender)
        return _twiml_response("Please send a message and I'll reply!")

    # ── Block check ───────────────────────────
    if await is_user_blocked(sender):
        logger.warning("Blocked user attempted contact: %s", sender)
        return _twiml_response("This number has been blocked from the service.")

    # ── Rate limiting ─────────────────────────
    if is_rate_limited(sender):
        return _twiml_response(
            "You're sending too many messages. Please wait a minute and try again."
        )

    try:
        # ── Get or create user ────────────────
        user = await get_or_create_user(sender)
        user_id = user["id"]

        # ── Save inbound message ──────────────
        await save_message(
            user_id=user_id,
            direction="inbound",
            body=message_body,
            twilio_sid=MessageSid,
        )

        # ── Fetch conversation history ────────
        history = await get_conversation_history(user_id, limit=10)

        # ── Generate AI response ──────────────
        logger.info("Generating response for user_id=%d", user_id)
        ai_reply = await generate_response(message_body, history=history)

        # ── Save outbound message ─────────────
        await save_message(
            user_id=user_id,
            direction="outbound",
            body=ai_reply,
        )

        logger.info(
            "Replying to %s  reply_length=%d chars", sender, len(ai_reply)
        )

        # Return TwiML — Twilio will send this as the reply SMS
        return _twiml_response(ai_reply)

    except RuntimeError as exc:
        # Ollama is down or unreachable
        logger.error("LLM service error for %s: %s", sender, exc)
        return _twiml_response(
            "Sorry, I'm having trouble thinking right now. Please try again shortly."
        )
    except Exception:
        logger.exception("Unhandled error processing SMS from %s", sender)
        return _twiml_response(
            "Something went wrong on our end. Please try again later."
        )


@router.post("/test")
async def test_sms(
    to: str = Form(...),
    message: str = Form(default="Hello from AISM!"),
) -> dict:
    """
    Dev/test endpoint to send an outbound SMS without going through the LLM.
    Useful for verifying Twilio is configured correctly.
    """
    settings = get_settings()
    if not settings.twilio_account_sid:
        raise HTTPException(status_code=500, detail="Twilio not configured")

    sids = await send_sms(to=to, body=message)
    return {"status": "sent", "to": to, "segments": len(sids), "sids": sids}
