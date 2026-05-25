"""
AISM — In-memory per-user rate limiter.

Uses a sliding-window counter backed by timestamps stored per phone number.
"""

from __future__ import annotations

import logging
import time
from collections import defaultdict

from app.config import get_settings

logger = logging.getLogger("aism.services.rate_limiter")

# phone_number → list of request timestamps
_request_log: dict[str, list[float]] = defaultdict(list)


def is_rate_limited(phone_number: str) -> bool:
    """
    Check if a phone number has exceeded the rate limit.
    Returns True if they should be throttled.
    """
    settings = get_settings()
    now = time.time()
    window = settings.rate_limit_window_seconds
    max_requests = settings.rate_limit_max_requests

    # Prune old timestamps outside the window
    timestamps = _request_log[phone_number]
    _request_log[phone_number] = [
        ts for ts in timestamps if now - ts < window
    ]

    if len(_request_log[phone_number]) >= max_requests:
        logger.warning(
            "Rate limit hit for %s  (%d requests in %ds window)",
            phone_number, max_requests, window,
        )
        return True

    # Record this request
    _request_log[phone_number].append(now)
    return False


def get_remaining_requests(phone_number: str) -> int:
    """Return how many requests the user has left in the current window."""
    settings = get_settings()
    now = time.time()
    window = settings.rate_limit_window_seconds

    timestamps = [
        ts for ts in _request_log.get(phone_number, [])
        if now - ts < window
    ]
    return max(0, settings.rate_limit_max_requests - len(timestamps))
