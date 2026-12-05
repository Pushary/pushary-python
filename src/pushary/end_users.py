"""End users resource: what Pushary knows about one of your end users.

For Partners. ``call_status`` tells whether an unanswered decision can ring the
end user. It never returns their phone number.
"""

from __future__ import annotations

from typing import Any, Callable, Dict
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
