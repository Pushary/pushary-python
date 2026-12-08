"""End users resource: what Pushary knows about one of your end users.

For Partners. ``call_status`` tells whether an unanswered decision can ring the
end user. It never returns their phone number. ``message`` sends the end user a
plain message with no question attached.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, Optional
from urllib.parse import quote

RequestFn = Callable[..., Dict[str, Any]]


class EndUsersResource:
    """Obtain an instance from ``PusharyServer(...).end_users``."""

    def __init__(self, request: RequestFn) -> None:
        self._request = request

    def call_status(self, external_id: str) -> Dict[str, Any]:
        """Whether an unanswered decision can ring ``external_id``.

        Returns a dict with ``callsOn`` (your calls are on, you allow them, and the
        end user turned calls on with a confirmed number), ``numberConfirmed`` and
        ``country`` (ISO 3166, or None). A bound key reads only its own end user.
        Raises ``PusharyError`` with status 404 for an end user who never connected.
        Needs a Pushary server from 2.11.0 onward.
        """

        return self._request("GET", f"/end-users/{quote(str(external_id), safe='')}/calls")

    def message(
        self,
        external_id: str,
        *,
        title: str,
        body: str,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Send ``external_id`` a plain message on their phone or Mac.

        ``title`` is at most 120 characters and ``body`` at most 1,000. Each message
        counts as one decision request on the Partner plan, and an end user receives
        at most 20 an hour. A retry with the same ``idempotency_key`` and content
        returns the first message with ``idempotent`` True and is not counted again.
        Returns ``messageId``, ``externalId``, ``createdAt``, ``idempotent``,
        ``pushedDevices`` and ``metered``. Raises ``PusharyError`` on a refusal, for
        example status 429 with code ``end_user_message_rate_limited``.
        """

        return self._request(
            "POST",
            f"/end-users/{quote(str(external_id), safe='')}/messages",
            body={"title": title, "body": body},
            headers=None if idempotency_key is None else {"Idempotency-Key": idempotency_key},
        )
