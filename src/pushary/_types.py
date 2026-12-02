"""Typed shapes for the decision payloads.

The client methods return plain ``dict`` objects parsed straight from the API
response. These ``TypedDict`` definitions describe the keys those dicts carry so
editors and type checkers can help, without forcing any runtime conversion.
"""

from __future__ import annotations

from typing import List, Optional

try:  # TypedDict and Literal live in typing on Python 3.9+
    from typing import Literal, TypedDict
except ImportError:  # pragma: no cover - defensive for very old runtimes
    from typing_extensions import Literal, TypedDict  # type: ignore


DecisionType = Literal["confirm", "select", "input"]
"""How the human answers: a yes/no confirm, a fixed set of options, or free text."""

DecisionStatus = Literal["pending", "answered", "expired", "cancelled"]
"""Lifecycle state of a decision."""

CreatedDecisionStatus = Literal["pending", "answered", "expired", "cancelled", "stopped"]
"""What ``decisions.create`` and ``decisions.ask`` can report.

``stopped`` means the workspace kill switch refused the create: no decision was
opened and nobody was asked. ``ask`` also reports it when the agent was stopped
while it waited, and then the decision it opened was cancelled. It is terminal
and never an approval. Reading a decision (``get``, ``answer``, ``cancel``) never
returns it.
"""


class CreateDecisionResponse(TypedDict, total=False):
    """Shape returned by ``decisions.create``.

    Without ``wait`` the API returns immediately with ``status`` "pending" and
    ``answered`` False. With ``wait`` it may already carry the resolved
    ``value`` when the human answered inside the window, or a ``hint`` telling
    you to poll ``pollUrl`` if it did not.

    On ``status`` "stopped" the ``decisionId`` names no stored decision, so there
    is nothing to poll, answer or cancel, and ``handoffAction`` is "stop".
    """

    decisionId: str
    question: str
    type: DecisionType
    decisionPageUrl: str
    approvalUrl: str
    pollUrl: str
    expiresInSeconds: int
    status: CreatedDecisionStatus
    answered: bool
    value: Optional[str]
    hint: str
    handoffAction: Literal["stop"]


class Decision(TypedDict, total=False):
    """Shape returned by ``decisions.get``, the durable view of one decision.

    A ``get`` with ``wait`` that returns ``cancelled`` because the agent was stopped
    can carry ``handoffAction`` "stop" and a ``hint``.
    """

    decisionId: str
    status: DecisionStatus
    answered: bool
    value: Optional[str]
    type: DecisionType
    question: str
    options: Optional[List[str]]
    externalId: Optional[str]
    createdAt: str
    answeredAt: Optional[str]
    expiresAt: Optional[str]
    handoffAction: Literal["stop"]
    hint: str


class CancelDecisionResponse(TypedDict, total=False):
    """Shape returned by ``decisions.cancel``."""

    decisionId: str
    cancelled: bool
    status: DecisionStatus


class WebhookSecretResponse(TypedDict, total=False):
    """Shape returned by ``decisions.get_webhook_secret`` and
    ``decisions.rotate_webhook_secret``.
    """

    webhookSecret: str
