"""Decisions resource: create, poll, answer, and cancel human-in-the-loop
decisions, plus manage the webhook secret.
"""

from __future__ import annotations

import time
import uuid
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import quote

from ._polling import (
    TRANSPORT_FAILURES,
    failed_poll_delay_seconds,
    is_transient_poll_failure,
    pending_poll_delay_seconds,
)
from ._media_upload import MediaContent, upload_labeled_media
from ._types import DecisionMediaReference
from ._util import is_approved
from .errors import PusharyError

RequestFn = Callable[..., Dict[str, Any]]

# One long-poll window. The server caps GET ?wait at 55s, so ask() loops windows
# of this size until the decision resolves or the caller deadline passes.
_POLL_WINDOW_SECONDS = 50
_DEFAULT_ASK_TIMEOUT_SECONDS = 55.0
_DECISION_MEDIA_RESERVATION_PATH = "/decisions/media"


def _ask_status_of_polled_decision(polled: Dict[str, Any], previous: str) -> str:
    if polled.get("handoffAction") == "stop":
        return "stopped"
    return polled.get("status", previous)


class DecisionsResource:
    """Ask a specific end-user to approve something, then resume on their answer.

    Obtain an instance from ``PusharyServer(...).decisions``. Every method
    returns the parsed JSON body as a ``dict`` and raises ``PusharyError`` on a
    non-2xx response.
    """

    def __init__(self, request: RequestFn) -> None:
        self._request = request

    def create(
        self,
        question: str,
        *,
        type: str = "confirm",
        options: Optional[List[str]] = None,
        external_id: Optional[str] = None,
        email: Optional[str] = None,
        callback_url: Optional[str] = None,
        agent_name: Optional[str] = None,
        context: Optional[str] = None,
        placeholder: Optional[str] = None,
        tool_name: Optional[str] = None,
        tool_target: Optional[str] = None,
        actor: Optional[str] = None,
        environment: Optional[str] = None,
        parameters: Optional[Dict[str, Any]] = None,
        presentation: Optional[Dict[str, Any]] = None,
        expires_in_seconds: Optional[int] = None,
        wait: Optional[bool] = None,
        timeout_seconds: Optional[int] = None,
        idempotency_key: Optional[str] = None,
        powered_by: Optional[bool] = None,
        require_reachable: Optional[bool] = None,
        require_device_unlock: Optional[bool] = None,
        approval_url: Optional[bool] = None,
        escalate: Optional[Dict[str, Any]] = None,
        fallback: Optional[Dict[str, Any]] = None,
        images: Optional[List[DecisionMediaReference]] = None,
        video: Optional[DecisionMediaReference] = None,
        request_timeout_seconds: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Create a decision and ask one end-user to approve it.

        Defaults to async (returns immediately with a decisionId); pass
        wait=True to block up to ~55s for a fast answer. Always pass
        idempotency_key so a retried call does not ask the same human twice.

        ``type`` is "confirm" (yes/no), "select" (needs ``options``), or "input"
        (free text). ``external_id`` targets the specific end-user to notify.
        ``email``, when set and Slack is connected, DMs that specific person instead
        of the shared channel. ``callback_url`` receives the signed webhook when the
        human answers.
        ``expires_in_seconds`` sets how long the decision stays open.
        ``timeout_seconds`` bounds the server-side wait when ``wait`` is True.
        ``require_reachable``, when True, makes this raise (HTTP 409) instead of
        opening a decision for an end-user with no enrolled device or push
        subscription, so an unreachable user fails fast rather than silently.
        ``approval_url``, when True with an ``external_id`` and a full-access key,
        adds a short-lived ``approvalUrl`` to the result that you deliver yourself.
        ``require_device_unlock``, when True, asks for Face ID, a fingerprint or the
        passcode in the Pushary app before a yes counts. A no works from anywhere.
        ``escalate`` decides whether an unanswered decision rings the end user
        (since 2.9.0): ``{"call": False}`` never calls, ``{"call": {"afterSeconds": N}}``
        rings N seconds (60 to 3600) after the decision opens. Leave it out to apply
        your Calls settings. Only a full-access key can ask for a call.
        ``fallback`` (since 2.16.0) also sends the question as a push to someone
        else if the end user has not answered after ``afterSeconds`` (60 to 86400,
        less than the answer time): ``{"externalId": "manager-7", "afterSeconds": 600}``
        or ``{"team": {"targetKind": "role", "targetRole": "admin"}}``. Without
        ``afterSeconds`` the matching rule's delay applies. Whoever answers first
        decides. A full-access key can send either target; a key bound to one end
        user can send only a ``team`` fallback.
        ``images`` (up to two) and ``video`` (one) attach files from
        :meth:`upload_media` (since 2.19.0, Partner plan).

        Returns a dict with ``decisionId``, ``pollUrl``, ``decisionPageUrl``, the
        current ``status``, and (for a decision addressed to an end-user)
        ``reachable`` / ``reachableChannels`` / ``deviceCount``. A server from
        2.11.0 onward adds ``phoneCall`` (``status``, ``ringsAt``) when a call is
        planned, or ``phoneCallNotPlanned`` (``reason``) when it is not.
        """

        # Wire keys are camelCase even though the arguments are snake_case, and
        # only keys with a value are sent so unset options stay absent.
        body: Dict[str, Any] = {"question": question, "type": type}
        optional = {
            "options": options,
            "externalId": external_id,
            "email": email,
            "callbackUrl": callback_url,
            "agentName": agent_name,
            "context": context,
            "placeholder": placeholder,
            "toolName": tool_name,
            "toolTarget": tool_target,
            "actor": actor,
            "environment": environment,
            "parameters": parameters,
            "presentation": presentation,
            "expiresInSeconds": expires_in_seconds,
            "wait": wait,
            "timeoutSeconds": timeout_seconds,
            "idempotencyKey": idempotency_key,
            "poweredBy": powered_by,
            "requireReachable": require_reachable,
            "requireDeviceUnlock": require_device_unlock,
            "approvalUrl": approval_url,
            "escalate": escalate,
            "fallback": fallback,
            "images": images,
            "video": video,
        }
        for key, value in optional.items():
            if value is not None:
                body[key] = value
        return self._request("POST", "/decisions", body=body, **({"timeout_seconds": request_timeout_seconds} if request_timeout_seconds is not None else {}))

    def ask(
        self,
        question: str,
        *,
        type: str = "confirm",
        options: Optional[List[str]] = None,
        external_id: Optional[str] = None,
        email: Optional[str] = None,
        agent_name: Optional[str] = None,
        context: Optional[str] = None,
        placeholder: Optional[str] = None,
        tool_name: Optional[str] = None,
        tool_target: Optional[str] = None,
        actor: Optional[str] = None,
        environment: Optional[str] = None,
        parameters: Optional[Dict[str, Any]] = None,
        presentation: Optional[Dict[str, Any]] = None,
        expires_in_seconds: Optional[int] = None,
        idempotency_key: Optional[str] = None,
        powered_by: Optional[bool] = None,
        callback_url: Optional[str] = None,
        require_reachable: Optional[bool] = None,
        require_device_unlock: Optional[bool] = None,
        approval_url: Optional[bool] = None,
        escalate: Optional[Dict[str, Any]] = None,
        fallback: Optional[Dict[str, Any]] = None,
        images: Optional[List[DecisionMediaReference]] = None,
        video: Optional[DecisionMediaReference] = None,
        timeout_seconds: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Create a decision and block until the human answers or the deadline passes.

        This is the one call most agents need. It creates the decision and polls
        durably until the person answers or ``timeout_seconds`` (default 55,
        serverless-safe) elapses. The decision stays answerable for its full
        lifetime, so an ``{"answered": False}`` return can still be resolved later
        via ``get`` or a ``callback_url``.

        Idempotency is caller intent, never inferred from content: without an
        ``idempotency_key`` a fresh unique key is used per call, so two asks with
        the same text never collapse into one silent auto-approval. Pass your own
        stable ``idempotency_key`` (tied to your operation id) only when you WANT a
        retried call to dedupe.

        Returns a dict with ``decisionId``, ``status``, ``answered``, ``value``,
        ``type``, and a fail-closed ``approved`` flag (true only when answered and,
        for a confirm, affirmative). With ``approval_url=True`` it also carries the
        ``approvalUrl`` the create response returned, when there is one. It carries
        ``phoneCall`` or ``phoneCallNotPlanned`` and ``fallback`` from the create response, and
        ``answeredVia`` and ``note`` once answered, when the server sends them.
        ``status`` is "stopped" when the workspace kill switch refused the create:
        no decision was opened, so the ``decisionId`` is not one to poll. It is
        also "stopped" when the agent was stopped while the ask waited, and the
        decision it opened was cancelled.
        """

        budget = max(0.0, _DEFAULT_ASK_TIMEOUT_SECONDS if timeout_seconds is None else float(timeout_seconds))
        deadline = time.monotonic() + budget
        key = idempotency_key or uuid.uuid4().hex
        created = self.create(
            question,
            type=type,
            options=options,
            external_id=external_id,
            email=email,
            agent_name=agent_name,
            context=context,
            placeholder=placeholder,
            tool_name=tool_name,
            tool_target=tool_target,
            actor=actor,
            environment=environment,
            parameters=parameters,
            presentation=presentation,
            expires_in_seconds=expires_in_seconds,
            powered_by=powered_by,
            callback_url=callback_url,
            require_reachable=require_reachable,
            require_device_unlock=require_device_unlock,
            approval_url=approval_url,
            escalate=escalate,
            fallback=fallback,
            images=images,
            video=video,
            idempotency_key=key,
            wait=False,
            request_timeout_seconds=budget or 65.0,
        )

        decision_id = created.get("decisionId")
        status = created.get("status", "pending")
        answered = bool(created.get("answered"))
        value = created.get("value")
        resolved_type = created.get("type") or type
        answer_origin = _answer_origin_of(created, {})

        consecutive_failures = 0
        while status == "pending" and decision_id:
            poll_started_at = time.monotonic()
            remaining = deadline - poll_started_at
            if remaining <= 0:
                break
            wait_seconds = max(1, min(_POLL_WINDOW_SECONDS, int(remaining) + 1))
            try:
                polled = self.get(decision_id, wait=wait_seconds, request_timeout_seconds=remaining)
            except (PusharyError, *TRANSPORT_FAILURES) as error:
                if not is_transient_poll_failure(error):
                    if isinstance(error, PusharyError):
                        error.decision_id = decision_id
                    raise
                consecutive_failures += 1
                next_poll_delay = failed_poll_delay_seconds(error, consecutive_failures)
            else:
                consecutive_failures = 0
                status = _ask_status_of_polled_decision(polled, status)
                answered = bool(polled.get("answered"))
                value = polled.get("value")
                resolved_type = polled.get("type") or resolved_type
                answer_origin = _answer_origin_of(polled, answer_origin)
                next_poll_delay = pending_poll_delay_seconds(time.monotonic() - poll_started_at)
            if status == "pending":
                time.sleep(max(0.0, min(next_poll_delay, deadline - time.monotonic())))

        return {
            "decisionId": decision_id,
            "status": status,
            "answered": answered,
            "value": value,
            "type": resolved_type,
            "approved": is_approved(status, resolved_type, value),
            # Surfaced from the create response so a caller can tell an unanswered
            # decision that reached nobody (reachable=False) from a real decline.
            "reachable": created.get("reachable"),
            "reachableChannels": created.get("reachableChannels"),
            "deviceCount": created.get("deviceCount"),
            "requireDeviceUnlock": created.get("requireDeviceUnlock"),
            "deviceUnlockReady": created.get("deviceUnlockReady"),
            **({"approvalUrl": created["approvalUrl"]} if created.get("approvalUrl") else {}),
            **_phone_call_plan_of(created),
            **answer_origin,
        }

    def get(self, decision_id: str, *, wait: Optional[int] = None, request_timeout_seconds: Optional[float] = None) -> Dict[str, Any]:
        """Fetch the current state of a decision.

        Pass wait=N to long-poll for up to N seconds (capped server-side around
        55s) so the call returns as soon as the human answers instead of on the
        next poll. Returns a dict with ``status``, ``answered``, and ``value``.
        """

        params = {"wait": wait} if wait is not None else None
        return self._request("GET", f"/decisions/{_seg(decision_id)}", params=params, **({"timeout_seconds": request_timeout_seconds} if request_timeout_seconds is not None else {}))

    def answer(self, decision_id: str, answer: str, *, answered_by: Optional[str] = None) -> Dict[str, Any]:
        """Record an answer for a decision on the human's behalf.

        Useful when your own surface (not the Pushary decision page) collected
        the answer. Any waiting ``get`` or ``create`` call resolves immediately.
        Pushary records the answer as coming from your app (``partner_app``).
        Pass ``answered_by`` with your own id for the signed-in user who chose
        it (1 to 64 characters, no slash, no control characters, no leading or
        trailing spaces; an id, not an email address). Reads and webhooks then
        return ``answeredBy: {"kind": "partner_user", "partnerUserId": ...}``.
        The server refuses an invalid id with a 400 and records nothing.
        """

        body: Dict[str, Any] = {"answer": answer}
        if answered_by is not None:
            body["answeredBy"] = answered_by
        return self._request("POST", f"/decisions/{_seg(decision_id)}", body=body)

    def cancel(self, decision_id: str) -> Dict[str, Any]:
        """Cancel a still-open decision so it can no longer be answered."""

        return self._request("DELETE", f"/decisions/{_seg(decision_id)}")

    def upload_media(self, content: MediaContent, *, content_type: str, label: str) -> DecisionMediaReference:
        """Upload one image or video for a decision and return ``{"id", "label"}``.

        ``content`` is the file's bytes or a path to it. ``content_type`` is
        ``image/png``, ``image/jpeg`` or ``image/webp`` (up to 2 MiB), or
        ``video/mp4``, ``video/webm`` or ``video/quicktime`` (up to 32 MiB), and
        must match the file. Pass the result in ``images`` or ``video`` on
        :meth:`create` or :meth:`ask`. Files expire 48 hours after upload.
        Requires the Partner plan. Raises ``PusharyError``: a refused
        reservation carries the server's ``code`` in ``body`` (for example
        ``media_budget_exhausted``, or ``media_key_budget_exhausted`` when the
        end user of a bound key spent their daily limit), a refused upload carries
        ``media_upload_failed``.
        """

        return upload_labeled_media(self._request, _DECISION_MEDIA_RESERVATION_PATH, content, content_type, label)

    def get_webhook_secret(self) -> Dict[str, Any]:
        """Return the current webhook secret used to sign decision callbacks."""

        return self._request("GET", "/webhook-secret")

    def rotate_webhook_secret(self) -> Dict[str, Any]:
        """Rotate the webhook secret and return the new value.

        The previous secret stops verifying once rotated, so update every
        receiver before you rely on the new one.
        """

        return self._request("POST", "/webhook-secret")


_PHONE_CALL_PLAN_KEYS = ("phoneCall", "phoneCallNotPlanned", "fallback", "fallbackNotPlanned")
_ANSWER_ORIGIN_KEYS = ("answeredVia", "note")


def _phone_call_plan_of(created: Dict[str, Any]) -> Dict[str, Any]:
    return {key: created[key] for key in _PHONE_CALL_PLAN_KEYS if isinstance(created.get(key), dict)}


def _answer_origin_of(decision: Dict[str, Any], previous: Dict[str, Any]) -> Dict[str, Any]:
    origin = {key: decision[key] for key in _ANSWER_ORIGIN_KEYS if isinstance(decision.get(key), str)}
    return origin or previous


def _seg(value: str) -> str:
    """Percent-encode a single path segment so an id cannot alter the route."""

    return quote(str(value), safe="")
