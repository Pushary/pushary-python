"""Authorization rules resource: rules that decide your end users' actions.

For Partners. Use your full-access key. A bound key cannot manage rules.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Sequence, cast
from urllib.parse import quote

from ._types import AuthorizationRule

RequestFn = Callable[..., Dict[str, Any]]

_UNSET: Any = object()


def _approval_timing(
    expires_in_seconds: Optional[int],
    call_after_seconds: Optional[int],
    fallback_after_seconds: Optional[int] = None,
    fallback_team: Optional[Dict[str, str]] = None,
    require_device_unlock: Optional[bool] = None,
) -> Dict[str, Any]:
    timing: Dict[str, Any] = {}
    if expires_in_seconds is not None:
        timing["expiresInSeconds"] = expires_in_seconds
    if call_after_seconds is not None:
        timing["callAfterSeconds"] = call_after_seconds
    if fallback_after_seconds is not None:
        timing["fallbackAfterSeconds"] = fallback_after_seconds
    if fallback_team is not None:
        timing["fallbackTeam"] = fallback_team
    if require_device_unlock is not None:
        timing["requireDeviceUnlock"] = require_device_unlock
    return timing


def _rule_path(rule_id: str) -> str:
    return f"/authorization-rules/{quote(str(rule_id), safe='')}"


class AuthorizationRulesResource:
    """Obtain an instance from ``PusharyServer(...).authorization_rules``. Requires the Partner plan."""

    def __init__(self, request: RequestFn) -> None:
        self._request = request

    def list(self, *, external_id: Optional[str] = None) -> List[AuthorizationRule]:
        """Every rule on the site, or only the rules for one end user when ``external_id`` is given."""

        params = None if external_id is None else {"externalId": external_id}
        result = self._request("GET", "/authorization-rules", params=params)
        rules = result.get("rules")
        return cast(List[AuthorizationRule], rules) if isinstance(rules, list) else []

    def create(
        self,
        tool_pattern: str,
        effect: str,
        conditions: Sequence[Dict[str, Any]] = (),
        *,
        description: Optional[str] = None,
        expires_in_seconds: Optional[int] = None,
        call_after_seconds: Optional[int] = None,
        fallback_after_seconds: Optional[int] = None,
        fallback_team: Optional[Dict[str, str]] = None,
        require_device_unlock: Optional[bool] = None,
        external_id: Optional[str] = None,
    ) -> AuthorizationRule:
        """Create a rule. ``effect`` is "allow", "deny" or "require_approval".

        Pass ``external_id`` to make the rule for one enrolled end user. When one
        of their rules names an action, only their rules decide it for them.

        On a "require_approval" rule, ``expires_in_seconds`` (60 to 86400) is how
        long the person has to answer, and ``call_after_seconds`` (60 to 3600) phones
        them if they have not. When time runs out, the action is not approved.
        ``fallback_team`` (``{"targetKind": "role", "targetRole": "admin"}`` or
        ``{"targetKind": "member", "targetUserId": ...}``) and
        ``fallback_after_seconds`` (60 to 86400) also ask those workspace members
        when the end user has not answered by then. A team needs the delay.
        ``require_device_unlock`` asks for Face ID, a fingerprint or the passcode in
        the Pushary app before a yes counts. It cannot be combined with
        ``call_after_seconds`` or ``fallback_team``.

        Raises ``PusharyError`` with status 400 for an invalid rule or an end user
        who is not enrolled, and 409 when the site already holds 200 workspace
        rules or the end user already has 50.
        """

        body: Dict[str, Any] = {
            "toolPattern": tool_pattern,
            "effect": effect,
            "conditions": list(conditions),
            **_approval_timing(expires_in_seconds, call_after_seconds, fallback_after_seconds, fallback_team, require_device_unlock),
        }
        if description is not None:
            body["description"] = description
        if external_id is not None:
            body["externalId"] = external_id
        return cast(AuthorizationRule, self._request("POST", "/authorization-rules", body=body).get("rule", {}))

    def update(
        self,
        rule_id: str,
        *,
        tool_pattern: Optional[str] = None,
        effect: Optional[str] = None,
        conditions: Optional[Sequence[Dict[str, Any]]] = None,
        description: Any = _UNSET,
        enabled: Optional[bool] = None,
        expires_in_seconds: Optional[int] = None,
        call_after_seconds: Optional[int] = None,
        fallback_after_seconds: Optional[int] = None,
        fallback_team: Optional[Dict[str, str]] = None,
        require_device_unlock: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Change a rule.

        To change what the rule says, pass ``tool_pattern``, ``effect`` and
        ``conditions`` together, with ``expires_in_seconds`` and
        ``call_after_seconds``, ``fallback_after_seconds`` and ``fallback_team`` if the rule keeps them. Leaving them out clears them. Pass ``enabled=False`` to turn it off, and
        ``description=None`` to clear the description.
        """

        body: Dict[str, Any] = {}
        if tool_pattern is not None:
            body["toolPattern"] = tool_pattern
        if effect is not None:
            body["effect"] = effect
        if conditions is not None:
            body["conditions"] = list(conditions)
        body.update(_approval_timing(expires_in_seconds, call_after_seconds, fallback_after_seconds, fallback_team, require_device_unlock))
        if description is not _UNSET:
            body["description"] = description
        if enabled is not None:
            body["enabled"] = enabled
        return self._request("PATCH", _rule_path(rule_id), body=body).get("rule", {})

    def delete(self, rule_id: str) -> Dict[str, Any]:
        """Delete a rule. Returns ``deleted`` and ``id``. Raises 404 for an unknown id."""

        return self._request("DELETE", _rule_path(rule_id))
