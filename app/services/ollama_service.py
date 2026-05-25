"""
AISM — Ollama (local LLM) service.

Sends prompts to the locally running Ollama instance and returns
SMS-optimised responses from the Mistral 7B model.
"""

from __future__ import annotations

import logging
import httpx

from app.config import get_settings
from app.models.schemas import OllamaRequest

logger = logging.getLogger("aism.services.ollama")

# System prompt engineered for concise SMS replies
SMS_SYSTEM_PROMPT = (
    "You are an AI assistant replying via SMS text message. "
    "Rules you MUST follow:\n"
    "1. Keep every reply under 155 characters if possible.\n"
    "2. Never use markdown, bullet points, or numbered lists.\n"
    "3. Never use emojis unless the user asks for them.\n"
    "4. Write in plain, conversational English.\n"
    "5. Give direct answers — no filler phrases like 'Great question!'.\n"
    "6. If you truly cannot answer in 155 chars, use at most 450 chars (3 SMS segments).\n"
    "7. Never mention that you are limited to SMS length.\n"
)


def _build_prompt(user_message: str, history: list[dict] | None = None) -> str:
    """
    Build a prompt string with optional conversation history.
    Uses Mistral's [INST] formatting for best results.
    """
    context_block = ""
    if history:
        # Include last few exchanges for context
        for msg in history[-6:]:  # max 3 exchanges (6 messages)
            role = "User" if msg["direction"] == "inbound" else "Assistant"
            context_block += f"{role}: {msg['body']}\n"

    prompt = (
        f"[INST] {SMS_SYSTEM_PROMPT}\n"
    )
    if context_block:
        prompt += f"\nConversation so far:\n{context_block}\n"
    prompt += f"User: {user_message} [/INST]"

    return prompt


async def generate_response(
    user_message: str,
    history: list[dict] | None = None,
    max_retries: int = 2,
) -> str:
    """
    Send the user's message to the local Ollama Mistral model
    and return the generated text.

    Retries up to `max_retries` times on transient failures.
    """
    settings = get_settings()
    url = f"{settings.ollama_base_url}/api/generate"
    prompt = _build_prompt(user_message, history)

    payload = OllamaRequest(
        model=settings.ollama_model,
        prompt=prompt,
        stream=False,
        options={
            "temperature": 0.7,
            "top_p": 0.9,
            "num_predict": 200,  # keep generation short for SMS
        },
    )

    last_error: Exception | None = None

    for attempt in range(1, max_retries + 2):  # attempt 1, 2, 3
        try:
            logger.info(
                "Ollama request attempt %d/%d  model=%s",
                attempt, max_retries + 1, settings.ollama_model,
            )
            async with httpx.AsyncClient(timeout=settings.ollama_timeout) as client:
                resp = await client.post(url, json=payload.model_dump())
                resp.raise_for_status()
                data = resp.json()

            reply: str = data.get("response", "").strip()

            if not reply:
                logger.warning("Empty response from Ollama on attempt %d", attempt)
                continue

            # Post-process: strip markdown artefacts the model might sneak in
            reply = _sanitise_for_sms(reply)
            logger.info(
                "Ollama responded (%d chars) in attempt %d", len(reply), attempt
            )
            return reply

        except httpx.ConnectError:
            last_error = ConnectionError(
                "Cannot reach Ollama. Is it running? (ollama serve)"
            )
            logger.error("Ollama connection failed (attempt %d)", attempt)
        except httpx.HTTPStatusError as exc:
            last_error = exc
            logger.error(
                "Ollama HTTP %d (attempt %d): %s",
                exc.response.status_code, attempt, exc.response.text[:200],
            )
        except Exception as exc:
            last_error = exc
            logger.exception("Unexpected Ollama error (attempt %d)", attempt)

    # All retries exhausted
    logger.error("Ollama failed after %d attempts", max_retries + 1)
    raise RuntimeError(
        f"Failed to get response from Ollama: {last_error}"
    ) from last_error


async def check_ollama_health() -> bool:
    """Return True if the Ollama server is reachable."""
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            resp = await client.get(f"{settings.ollama_base_url}/api/tags")
            return resp.status_code == 200
    except Exception:
        return False


def _sanitise_for_sms(text: str) -> str:
    """Remove markdown formatting and excessive whitespace."""
    import re

    # Remove markdown bold/italic markers
    text = re.sub(r"\*{1,3}(.*?)\*{1,3}", r"\1", text)
    # Remove markdown links [text](url) → text
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    # Remove code blocks
    text = re.sub(r"`{1,3}[^`]*`{1,3}", "", text)
    # Remove # headers
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)
    # Collapse multiple newlines
    text = re.sub(r"\n{2,}", "\n", text)
    # Collapse multiple spaces
    text = re.sub(r" {2,}", " ", text)

    return text.strip()
