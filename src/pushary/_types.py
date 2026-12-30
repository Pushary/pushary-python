"""Typed shapes for the decision payloads.

The client methods return plain ``dict`` objects parsed straight from the API
response. These ``TypedDict`` definitions describe the keys those dicts carry so
editors and type checkers can help, without forcing any runtime conversion.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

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


DecisionAnswerSource = Literal[
    "dashboard", "mobile_app", "mobile_background", "decide_page", "live_page",
    "answer_link", "inbox", "slack", "mac_app", "voice_call", "sandbox",
    "telegram", "teams", "windows_app", "linux_app", "partner_app", "partner_widget",
    "recommended_answer",
]
"""Where an answer came from. ``voice_call`` is an answer given on a phone call. ``partner_app``
(2.20.0 or later) is an answer your server recorded with ``decisions.answer``."""

PhoneCallStatus = Literal["planned", "waiting_for_calling_hours"]

PhoneCallNotPlannedReason = Literal[
    "calls_off", "partner_trial", "brand_unverified", "no_end_user", "sandbox",
    "not_requested", "no_confirmed_number", "outside_calling_hours",
    "daily_call_limit_reached", "spend_cap_reached", "price_unavailable",
    "expires_before_call", "question_not_callable", "lookup_failed",
]
"""Why an unanswered decision will not ring the end user. Later servers may add reasons."""


class PlannedPhoneCall(TypedDict):
    """A call that rings at ``ringsAt`` (ISO 8601) if the decision is still waiting."""

    status: PhoneCallStatus
    ringsAt: str


class PhoneCallNotPlanned(TypedDict):
    reason: PhoneCallNotPlannedReason


class EndUserMessageResult(TypedDict):
    """Shape returned by ``end_users.message``."""

    messageId: str
    externalId: str
    createdAt: str
    idempotent: bool
    pushedDevices: int
    metered: bool


class EndUserCallStatus(TypedDict):
    """Shape returned by ``end_users.call_status``. The number is never returned."""

    callsOn: bool
    numberConfirmed: bool
    country: Optional[str]


class CreateDecisionResponse(TypedDict, total=False):
    """Shape returned by ``decisions.create``.

    Without ``wait`` the API returns immediately with ``status`` "pending" and
    ``answered`` False. With ``wait`` it may already carry the resolved
    ``value`` when the human answered inside the window, or a ``hint`` telling
    you to poll ``pollUrl`` if it did not.

    On ``status`` "stopped" the ``decisionId`` names no stored decision, so there
    is nothing to poll, answer or cancel, and ``handoffAction`` is "stop". A create
    that waited can also return ``cancelled`` with ``handoffAction`` "stop" when the
    agent was stopped before the answer counted.
    """

    decisionId: str
    question: str
    type: DecisionType
    requireDeviceUnlock: bool
    """True when a yes needs Face ID, a fingerprint or the passcode in the Pushary app. Absent otherwise."""
    deviceUnlockReady: bool
    """Whether this end user has opened a Pushary phone app that can do the check, 1.0.99 or later."""
    decisionPageUrl: str
    approvalUrl: str
    pollUrl: str
    expiresInSeconds: int
    status: CreatedDecisionStatus
    answered: bool
    value: Optional[str]
    answeredAt: Optional[str]
    """When the question was answered. On a create that waited and on an idempotent replay (2.22.0 or later)."""
    answeredVia: Optional[DecisionAnswerSource]
    """Where the answer came from. On a create that waited and on an idempotent replay (2.22.0 or later)."""
    note: Optional[str]
    """The person's own words with the answer. They never turn a no into a yes (2.22.0 or later)."""
    hint: str
    handoffAction: Literal["stop"]
    phoneCall: PlannedPhoneCall
    phoneCallNotPlanned: PhoneCallNotPlanned
    fallback: Dict[str, Any]
    """The fallback person planned for this decision: ``status``, ``afterSeconds``, ``sendsAt`` and ``externalId`` or ``team``."""


class DecisionMediaReference(TypedDict):
    """An uploaded image or video to attach to a decision, from ``decisions.upload_media``."""

    id: str
    label: str


class DecisionMediaLink(TypedDict):
    """A labeled, signed link to one attached file. A bearer link: keep it out of logs."""

    label: str
    url: str


class DecisionMedia(TypedDict, total=False):
    """The images and video attached to a decision, while they have not expired."""

    images: List[DecisionMediaLink]
    video: DecisionMediaLink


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
    answeredVia: Optional[DecisionAnswerSource]
    note: Optional[str]
    fallback: Dict[str, Any]
    """The fallback person planned for this decision and where it stands (2.16.0 or later)."""
    answeredBy: Dict[str, str]
    """Who answered a decision for one end user: ``kind`` "end_user" or "fallback", with ``externalId`` or ``userId``.
    ``kind`` "partner_user" with ``partnerUserId`` (2.20.0 or later) repeats the ``answered_by`` your
    server passed to ``decisions.answer``: your claim, recorded and not checked."""
    media: DecisionMedia
    """Signed links to the attached images and video while the decision is pending or answered (2.19.0 or later)."""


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


class AuthorizationRule(TypedDict):
    """Shape returned by ``authorization_rules.list`` and ``authorization_rules.create``."""

    id: str
    toolPattern: str
    effect: Literal["allow", "deny", "require_approval"]
    conditions: List[dict]
    description: Optional[str]
    externalId: Optional[str]
    """The end user this rule is for, or ``None`` for a workspace rule."""
    enabled: bool
    createdAt: str
    updatedAt: str
