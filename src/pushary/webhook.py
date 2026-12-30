"""Webhook signature verification.

When a human answers a decision, Pushary can POST the result to your
``callback_url``. The request carries two signature headers, both keyed with your
webhook secret:

- ``Pushary-Signature``: ``t=<unix seconds>,v1=<hex HMAC-SHA256 of "<t>.<raw body>">``.
  ``verify_timestamped_webhook_signature`` refuses it once its timestamp is more
  than 300 seconds from now, and refuses any value without a timestamp, so a
  captured callback cannot be replayed later. Use this one.
- ``X-Pushary-Signature``: the hex HMAC-SHA256 of the raw body alone.

Verify one before you trust the payload.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import time
from typing import Any, Dict, List, Optional, Tuple, Union

try:
    from typing import Literal, TypedDict
except ImportError:  # pragma: no cover
    from typing_extensions import Literal, TypedDict  # type: ignore

SIGNATURE_HEADER = "X-Pushary-Signature"
"""Name of the header that carries the body-only signature on inbound webhooks."""

TIMESTAMPED_SIGNATURE_HEADER = "Pushary-Signature"
"""Name of the header that carries the timestamped signature on inbound webhooks."""

DEFAULT_SIGNATURE_TOLERANCE_SECONDS = 300
"""How far a timestamped signature may sit from now, either way, by default."""


def _to_bytes(value: Union[str, bytes]) -> bytes:
    """Encode a value to bytes with utf-8, leaving bytes untouched."""

    if isinstance(value, bytes):
        return value
    return value.encode("utf-8")


def _hmac_hex(secret: str, content: bytes) -> bytes:
    return hmac.new(_to_bytes(secret), content, hashlib.sha256).hexdigest().encode("ascii")


def _same_signature(expected: bytes, provided: Union[str, bytes]) -> bool:
    provided_bytes = _to_bytes(provided)
    if len(expected) != len(provided_bytes):
        return False
    return hmac.compare_digest(expected, provided_bytes)


_MAX_TIMESTAMP_DIGITS = 12


def _parse_timestamped_signature(header: str) -> Optional[Tuple[int, List[str]]]:
    timestamp: Optional[int] = None
    signatures: List[str] = []
    for part in header.split(","):
        key, separator, value = part.strip().partition("=")
        if not separator:
            return None
        if key == "t":
            if not (value.isascii() and value.isdigit() and len(value) <= _MAX_TIMESTAMP_DIGITS):
                return None
            timestamp = int(value)
        elif key == "v1" and value:
            signatures.append(value)
    if timestamp is None or not signatures:
        return None
    return timestamp, signatures


def _is_timestamped_signature(signature: str) -> bool:
    return signature.lstrip().startswith("t=")


def _is_usable_tolerance(tolerance_seconds: float) -> bool:
    return math.isfinite(tolerance_seconds) and tolerance_seconds >= 0


def _has_one_timestamp(header: str) -> bool:
    return sum(1 for part in header.split(",") if part.strip().startswith("t=")) == 1


def _verify_timestamped(
    raw_body: Union[str, bytes],
    header: str,
    secret: str,
    tolerance_seconds: int,
    now_seconds: Optional[int],
) -> bool:
    parsed = _parse_timestamped_signature(header)
    if parsed is None:
        return False
    timestamp, signatures = parsed
    now = int(time.time()) if now_seconds is None else now_seconds
    if abs(now - timestamp) > tolerance_seconds:
        return False
    expected = _hmac_hex(secret, str(timestamp).encode("ascii") + b"." + _to_bytes(raw_body))
    return any(_same_signature(expected, signature) for signature in signatures)


def verify_webhook_signature(
    raw_body: Union[str, bytes],
    signature: Optional[str],
    secret: str,
    tolerance_seconds: int = DEFAULT_SIGNATURE_TOLERANCE_SECONDS,
    now_seconds: Optional[int] = None,
) -> bool:
    """Return True only if ``signature`` is a valid signature for ``raw_body``.

    Pass either header. The mode follows the value, so this alone gives no
    replay protection: use ``verify_timestamped_webhook_signature`` for new
    integrations. A ``Pushary-Signature`` value (``t=...,v1=...``) is checked
    against ``hmac.new(secret, f"{t}.".encode() + raw_body, sha256)`` and refused
    when ``t`` is more than ``tolerance_seconds`` (300 by default) from now. An
    ``X-Pushary-Signature`` value is checked against
    ``hmac.new(secret, raw_body, sha256).hexdigest()`` as before. Comparison is
    constant time. ``raw_body`` must be the exact bytes you received, not a
    re-serialized copy, because any change to the JSON changes the digest.

    Returns False when either ``signature`` or ``secret`` is empty, or on any
    mismatch. ``now_seconds`` overrides the clock, for tests.
    """

    if not signature or not secret:
        return False

    if _is_timestamped_signature(signature):
        return _verify_timestamped(raw_body, signature, secret, tolerance_seconds, now_seconds)

    return _same_signature(_hmac_hex(secret, _to_bytes(raw_body)), signature)


def verify_timestamped_webhook_signature(
    raw_body: Union[str, bytes],
    signature: Optional[str],
    secret: str,
    tolerance_seconds: int = DEFAULT_SIGNATURE_TOLERANCE_SECONDS,
    now_seconds: Optional[int] = None,
) -> bool:
    """Return True only if ``signature`` is a fresh ``Pushary-Signature`` for ``raw_body``.

    Pass the ``Pushary-Signature`` header (``TIMESTAMPED_SIGNATURE_HEADER``).
    Unlike ``verify_webhook_signature``, a value that is not
    ``t=<unix seconds>,v1=<hex>`` is refused, so a captured
    ``X-Pushary-Signature`` value moved into this header cannot be replayed. The
    timestamp must be within ``tolerance_seconds`` (300 by default) of now.
    ``raw_body`` must be the exact bytes you received. ``now_seconds`` overrides
    the clock, for tests.
    """

    if not signature or not secret or not _is_timestamped_signature(signature):
        return False

    if not _is_usable_tolerance(tolerance_seconds) or not _has_one_timestamp(signature):
        return False

    return _verify_timestamped(raw_body, signature, secret, tolerance_seconds, now_seconds)


DECISION_ANSWER_SOURCES = frozenset({
    "dashboard", "mobile_app", "mobile_background", "decide_page", "live_page",
    "answer_link", "inbox", "slack", "mac_app", "voice_call", "sandbox",
    "telegram", "teams", "windows_app", "linux_app", "partner_app", "partner_widget",
    "recommended_answer",
})


DECISION_TYPES = ("confirm", "select", "input")


def _answered_by_of(value: Any) -> Optional[Dict[str, str]]:
    if not isinstance(value, dict):
        return None
    kind = value.get("kind")
    external_id = _text_field(value, "externalId")
    if kind == "partner_user":
        partner_user_id = _text_field(value, "partnerUserId")
        return {"kind": "partner_user", "partnerUserId": partner_user_id} if partner_user_id else None
    if kind == "end_user":
        return {"kind": "end_user", "externalId": external_id} if external_id else None
    if kind != "fallback":
        return None
    if external_id:
        return {"kind": "fallback", "externalId": external_id}
    user_id = _text_field(value, "userId")
    return {"kind": "fallback", "userId": user_id} if user_id else None


def parse_decision_callback(raw_body: Union[str, bytes]) -> Optional[Dict[str, Any]]:
    """Parse a verified decision callback body into a dict, or None if it is not one.

    Verify the signature FIRST with ``verify_timestamped_webhook_signature`` -- this does no
    verification. Read ``answer`` (canonical; ``value`` is an alias) keyed by
    ``correlationId``; ``context`` echoes what you passed at create time, so a
    stateless resume can read your own state off it without a correlationId map.
    Since 2.9.0, ``answeredVia`` names where the answer came from ("voice_call"
    for a phone call) and ``note`` carries the end user's words when a condition
    they set on a call was recorded as a deny, whenever the server sends them.
    ``answeredBy`` says who answered a decision for one end user: ``kind``
    "end_user" or "fallback", with ``externalId`` or ``userId``, or "partner_user"
    with ``partnerUserId`` when your server passed ``answered_by`` to
    ``decisions.answer``. It is absent when Pushary did not see which person answered.
    """

    try:
        parsed = json.loads(raw_body)
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(parsed, dict):
        return None
    correlation_id = parsed.get("correlationId")
    answer = parsed.get("answer")
    if not isinstance(correlation_id, str) or not isinstance(answer, str):
        return None
    value = parsed.get("value")
    answered_at = parsed.get("answeredAt")
    result: Dict[str, Any] = {
        "correlationId": correlation_id,
        "answer": answer,
        "value": value if isinstance(value, str) else answer,
        "answeredAt": answered_at if isinstance(answered_at, str) else "",
    }
    decision_type = parsed.get("type")
    if isinstance(decision_type, str) and decision_type in DECISION_TYPES:
        result["type"] = decision_type
    context = parsed.get("context")
    if isinstance(context, str):
        result["context"] = context
    answered_via = parsed.get("answeredVia")
    if isinstance(answered_via, str) and answered_via in DECISION_ANSWER_SOURCES:
        result["answeredVia"] = answered_via
    note = parsed.get("note")
    if isinstance(note, str):
        result["note"] = note
    answered_by = _answered_by_of(parsed.get("answeredBy"))
    if answered_by is not None:
        result["answeredBy"] = answered_by
    return result


class EnrollmentEvent(TypedDict):
    """Body of an event sent to your events URL.

    ``channel`` is "phone" or "mac". Later releases may add more.
    """

    event: Literal["enrollment.disconnected"]
    eventId: str
    externalId: str
    channel: str
    occurredAt: str


def _text_field(body: Dict[str, Any], field: str) -> Optional[str]:
    value = body.get(field)
    return value if isinstance(value, str) and value else None


def parse_enrollment_event(raw_body: Union[str, bytes]) -> Optional[EnrollmentEvent]:
    """Parse a verified events URL body, or None if it is not a disconnect event.

    Verify the signature FIRST with ``verify_timestamped_webhook_signature``. Retries repeat
    the same ``eventId``.
    """

    try:
        parsed = json.loads(raw_body)
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(parsed, dict) or parsed.get("event") != "enrollment.disconnected":
        return None
    event_id = _text_field(parsed, "eventId")
    external_id = _text_field(parsed, "externalId")
    channel = _text_field(parsed, "channel")
    occurred_at = _text_field(parsed, "occurredAt")
    if event_id is None or external_id is None or channel is None or occurred_at is None:
        return None
    return {
        "event": "enrollment.disconnected",
        "eventId": event_id,
        "externalId": external_id,
        "channel": channel,
        "occurredAt": occurred_at,
    }


class ConnectionEvent(TypedDict):
    """A connect or a disconnect sent to your events URL. Read ``event`` to tell them apart."""

    event: Literal["enrollment.connected", "enrollment.disconnected"]
    eventId: str
    externalId: str
    channel: str
    occurredAt: str


def parse_connection_event(raw_body: Union[str, bytes]) -> Optional[ConnectionEvent]:
    """Parse a verified events URL body into a connect or a disconnect, or None.

    Verify the signature FIRST with ``verify_timestamped_webhook_signature``. Retries repeat
    the same ``eventId``.
    """

    try:
        parsed = json.loads(raw_body)
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(parsed, dict) or parsed.get("event") != "enrollment.connected":
        return parse_enrollment_event(raw_body)
    event_id = _text_field(parsed, "eventId")
    external_id = _text_field(parsed, "externalId")
    channel = _text_field(parsed, "channel")
    occurred_at = _text_field(parsed, "occurredAt")
    if event_id is None or external_id is None or channel is None or occurred_at is None:
        return None
    return {
        "event": "enrollment.connected",
        "eventId": event_id,
        "externalId": external_id,
        "channel": channel,
        "occurredAt": occurred_at,
    }


class DecisionExpiredEvent(TypedDict):
    """A question to one of your end users ran out of time with no answer. Never an approval."""

    event: Literal["decision.expired"]
    eventId: str
    decisionId: str
    externalId: str
    occurredAt: str


def parse_decision_expired_event(raw_body: Union[str, bytes]) -> Optional[DecisionExpiredEvent]:
    """Parse a verified events URL body into an expired question, or None.

    Verify the signature FIRST with ``verify_timestamped_webhook_signature``. Retries repeat
    the same ``eventId``.
    """

    try:
        parsed = json.loads(raw_body)
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(parsed, dict) or parsed.get("event") != "decision.expired":
        return None
    event_id = _text_field(parsed, "eventId")
    decision_id = _text_field(parsed, "decisionId")
    external_id = _text_field(parsed, "externalId")
    occurred_at = _text_field(parsed, "occurredAt")
    if event_id is None or decision_id is None or external_id is None or occurred_at is None:
        return None
    return {
        "event": "decision.expired",
        "eventId": event_id,
        "decisionId": decision_id,
        "externalId": external_id,
        "occurredAt": occurred_at,
    }


class DecisionRequestedEvent(TypedDict):
    """A question to one of your end users started waiting. Read it with ``decisions.get``."""

    event: Literal["decision.requested"]
    eventId: str
    decisionId: str
    externalId: str
    occurredAt: str
    expiresAt: Optional[str]


class DecisionClosedEvent(TypedDict):
    """A question to one of your end users stopped waiting. Never an approval: answered can be a no."""

    event: Literal["decision.closed"]
    eventId: str
    decisionId: str
    externalId: str
    occurredAt: str
    outcome: Literal["answered", "cancelled", "expired"]


def parse_decision_lifecycle_event(
    raw_body: Union[str, bytes],
) -> Optional[Union[DecisionRequestedEvent, DecisionClosedEvent]]:
    """Parse a verified events URL body into a question that opened or closed, or None.

    Verify the signature FIRST with ``verify_timestamped_webhook_signature``. Retries repeat
    the same ``eventId``.
    """

    try:
        parsed = json.loads(raw_body)
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(parsed, dict):
        return None
    event_id = _text_field(parsed, "eventId")
    decision_id = _text_field(parsed, "decisionId")
    external_id = _text_field(parsed, "externalId")
    occurred_at = _text_field(parsed, "occurredAt")
    if event_id is None or decision_id is None or external_id is None or occurred_at is None:
        return None
    if parsed.get("event") == "decision.requested":
        expires_at = _text_field(parsed, "expiresAt")
        if expires_at is None and ("expiresAt" not in parsed or parsed["expiresAt"] is not None):
            return None
        return {
            "event": "decision.requested",
            "eventId": event_id,
            "decisionId": decision_id,
            "externalId": external_id,
            "occurredAt": occurred_at,
            "expiresAt": expires_at,
        }
    outcome = parsed.get("outcome")
    if parsed.get("event") != "decision.closed" or outcome not in ("answered", "cancelled", "expired"):
        return None
    return {
        "event": "decision.closed",
        "eventId": event_id,
        "decisionId": decision_id,
        "externalId": external_id,
        "occurredAt": occurred_at,
        "outcome": outcome,
    }
