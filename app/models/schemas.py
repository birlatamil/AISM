"""
AISM — Pydantic request/response schemas.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class IncomingSMS(BaseModel):
    """Fields Twilio sends on the webhook POST."""
    From: str = Field(..., description="Sender phone number (E.164)")
    To: str = Field(..., description="Twilio phone number that received the SMS")
    Body: str = Field(..., description="SMS message body")
    MessageSid: str = Field(default="", description="Twilio message SID")
    AccountSid: str = Field(default="", description="Twilio account SID")
    NumMedia: str = Field(default="0", description="Number of media attachments")


class OllamaRequest(BaseModel):
    """Payload sent to the Ollama /api/generate endpoint."""
    model: str
    prompt: str
    stream: bool = False
    options: dict | None = None


class OllamaResponse(BaseModel):
    """Relevant fields from the Ollama /api/generate response."""
    model: str = ""
    response: str = ""
    done: bool = True
    total_duration: int | None = None
    eval_count: int | None = None


class HealthResponse(BaseModel):
    """Health-check response."""
    status: str = "ok"
    ollama_status: str = "unknown"
    database_status: str = "unknown"
    version: str = "1.0.0"


class StatsResponse(BaseModel):
    """Basic platform statistics."""
    total_users: int = 0
    total_messages: int = 0
    inbound_messages: int = 0
    outbound_messages: int = 0
