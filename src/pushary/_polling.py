from __future__ import annotations

import http.client
from email.utils import parsedate_to_datetime
from typing import Optional

from .errors import PusharyError

MIN_POLL_INTERVAL_SECONDS = 1.0
_FIRST_RETRY_DELAY_SECONDS = 0.5
_MAX_RETRY_DELAY_SECONDS = 5.0
_RETRY_DOUBLINGS_LIMIT = 16

TRANSPORT_FAILURES = (OSError, http.client.HTTPException)


def parse_retry_after_seconds(header: Optional[str], now: float) -> Optional[float]:
    value = header.strip() if header else ""
    if not value:
        return None
    if value.isascii() and value.isdigit():
        return float(value)
    try:
        return max(0.0, parsedate_to_datetime(value).timestamp() - now)
    except (TypeError, ValueError, OverflowError, IndexError):
        return None


def is_transient_poll_failure(error: Exception) -> bool:
    if not isinstance(error, PusharyError):
        return True
    return error.status is None or error.status == 429 or error.status >= 500


def pending_poll_delay_seconds(poll_duration: float) -> float:
    return max(0.0, MIN_POLL_INTERVAL_SECONDS - poll_duration)


def failed_poll_delay_seconds(error: Exception, consecutive_failures: int) -> float:
    doublings = min(consecutive_failures - 1, _RETRY_DOUBLINGS_LIMIT)
    backoff = min(_MAX_RETRY_DELAY_SECONDS, _FIRST_RETRY_DELAY_SECONDS * 2**doublings)
    retry_after = error.retry_after_seconds if isinstance(error, PusharyError) else None
    return max(backoff, retry_after or 0.0)
