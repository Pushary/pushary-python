"""Authorization rules resource: rules that decide your end users' actions.

For Partners. Use your full-access key. A bound key cannot manage rules.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Sequence
from urllib.parse import quote

RequestFn = Callable[..., Dict[str, Any]]

_UNSET: Any = object()


def _rule_path(rule_id: str) -> str:
    return f"/authorization-rules/{quote(str(rule_id), safe='')}"


class AuthorizationRulesResource:
    """Obtain an instance from ``PusharyServer(...).authorization_rules``. Requires the Partner plan."""

    def __init__(self, request: RequestFn) -> None:
        self._request = request

    def list(self) -> List[Dict[str, Any]]:
        """Every rule on the site."""

        result = self._request("GET", "/authorization-rules")
        rules = result.get("rules")
        return rules if isinstance(rules, list) else []

    def create(
        self,
        tool_pattern: str,
        effect: str,
        conditions: Sequence[Dict[str, Any]] = (),
        *,
        description: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a rule. ``effect`` is "allow", "deny" or "require_approval".

        Raises ``PusharyError`` with status 400 for an invalid rule and 409 when
        the site already holds 200 rules.
        """

        body: Dict[str, Any] = {
            "toolPattern": tool_pattern,
            "effect": effect,
            "conditions": list(conditions),
        }
        if description is not None:
            body["description"] = description
        return self._request("POST", "/authorization-rules", body=body).get("rule", {})

    def update(
        self,
        rule_id: str,
        *,
        tool_pattern: Optional[str] = None,
        effect: Optional[str] = None,
        conditions: Optional[Sequence[Dict[str, Any]]] = None,
        description: Any = _UNSET,
        enabled: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Change a rule.

        To change what the rule says, pass ``tool_pattern``, ``effect`` and
        ``conditions`` together. Pass ``enabled=False`` to turn it off, and
        ``description=None`` to clear the description.
        """

        body: Dict[str, Any] = {}
        if tool_pattern is not None:
            body["toolPattern"] = tool_pattern
        if effect is not None:
            body["effect"] = effect
        if conditions is not None:
            body["conditions"] = list(conditions)
        if description is not _UNSET:
            body["description"] = description
        if enabled is not None:
            body["enabled"] = enabled
        return self._request("PATCH", _rule_path(rule_id), body=body).get("rule", {})

    def delete(self, rule_id: str) -> Dict[str, Any]:
        """Delete a rule. Returns ``deleted`` and ``id``. Raises 404 for an unknown id."""

        return self._request("DELETE", _rule_path(rule_id))
