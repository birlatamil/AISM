"""
AISM — Twilio SMS service.

Handles sending outbound SMS messages via the Twilio REST API
and splitting long messages into SMS-safe segments.
"""

from __future__ import annotations

import logging
from twilio.rest import Client as TwilioClient

from app.config import get_settings

logger = logging.getLogger("aism.services.twilio")

_client: TwilioClient | None = None


def _get_client() -> TwilioClient:
    """Lazily initialise and return the Twilio client."""
    global _client
    if _client is None:
        settings = get_settings()
        if not settings.twilio_account_sid or not settings.twilio_auth_token:
            raise RuntimeError(
                "Twilio credentials are not configured. "
                "Set TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN in .env"
            )
        _client = TwilioClient(settings.twilio_account_sid, settings.twilio_auth_token)
        logger.info("Twilio client initialised")
    return _client


def split_sms(text: str, max_length: int = 160) -> list[str]:
    """
    Split a long message into SMS-safe segments.

    Tries to break on sentence boundaries, falls back to word boundaries,
    and as a last resort splits mid-word.
    """
    if len(text) <= max_length:
        return [text]

    segments: list[str] = []
    remaining = text.strip()

    while remaining:
        if len(remaining) <= max_length:
            segments.append(remaining)
            break

        # Try to find a sentence break within max_length
        chunk = remaining[:max_length]
        # Look for last sentence-ending punctuation
        for sep in [". ", "! ", "? ", ".\n", "!\n", "?\n"]:
            idx = chunk.rfind(sep)
            if idx != -1:
                segments.append(remaining[: idx + 1].strip())
                remaining = remaining[idx + 1 :].strip()
                break
        else:
            # Fall back to word boundary
            space_idx = chunk.rfind(" ")
            if space_idx > 20:  # at least 20 chars in the segment
                segments.append(remaining[:space_idx].strip())
                remaining = remaining[space_idx:].strip()
            else:
                # Hard split
                segments.append(remaining[:max_length].strip())
                remaining = remaining[max_length:].strip()

    return segments


async def send_sms(to: str, body: str) -> list[str]:
    """
    Send an SMS via Twilio. Long messages are split into segments.
    Returns a list of Twilio message SIDs.
    """
    settings = get_settings()
    client = _get_client()
    segments = split_sms(body, max_length=settings.sms_max_length)

    # Cap the number of segments
    if len(segments) > settings.sms_max_segments:
        segments = segments[: settings.sms_max_segments]
        segments[-1] = segments[-1][:155] + "..."

    sids: list[str] = []
    for i, segment in enumerate(segments, 1):
        try:
            message = client.messages.create(
                body=segment,
                from_=settings.twilio_phone_number,
                to=to,
            )
            sids.append(message.sid)
            logger.info(
                "Sent SMS segment %d/%d to %s  sid=%s",
                i, len(segments), to, message.sid,
            )
        except Exception:
            logger.exception("Failed to send SMS segment %d to %s", i, to)
            raise

    return sids
