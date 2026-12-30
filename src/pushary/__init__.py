"""Pushary Python SDK.

Human-in-the-loop decisions for AI products: create a decision, ask a specific
end-user to approve it, and resume on their answer via webhook or poll. Zero
runtime dependencies, stdlib only.
"""

from __future__ import annotations

from ._types import (
    AuthorizationRule,
    CancelDecisionResponse,
    CreateDecisionResponse,
    CreatedDecisionStatus,
    Decision,
    DecisionAnswerSource,
    DecisionMedia,
    DecisionMediaLink,
    DecisionMediaReference,
    DecisionStatus,
    DecisionType,
    EndUserCallStatus,
    EndUserMessageResult,
    PhoneCallNotPlanned,
    PhoneCallNotPlannedReason,
    PhoneCallStatus,
    PlannedPhoneCall,
    WebhookSecretResponse,
)
from ._util import deterministic_key, is_approved
from .authorization_rules import AuthorizationRulesResource
from .client import PusharyServer
from .decisions import DecisionsResource
from .end_users import EndUsersResource
from .keys import KeysResource
from .reminders import RemindersResource
from ._media_upload import MEDIA_UPLOAD_FAILED, MEDIA_UPLOAD_TICKET_INVALID
from .errors import PusharyError
from .webhook import (
    DEFAULT_SIGNATURE_TOLERANCE_SECONDS,
    SIGNATURE_HEADER,
    TIMESTAMPED_SIGNATURE_HEADER,
    ConnectionEvent,
    DecisionClosedEvent,
    DecisionExpiredEvent,
    DecisionRequestedEvent,
    EnrollmentEvent,
    parse_decision_callback,
    parse_connection_event,
    parse_decision_expired_event,
    parse_decision_lifecycle_event,
    parse_enrollment_event,
    verify_timestamped_webhook_signature,
    verify_webhook_signature,
)

__version__ = "2.24.0"

__all__ = [
    "PusharyServer",
    "AuthorizationRulesResource",
    "DecisionsResource",
    "EndUsersResource",
    "KeysResource",
    "RemindersResource",
    "PusharyError",
    "MEDIA_UPLOAD_FAILED",
    "MEDIA_UPLOAD_TICKET_INVALID",
    "verify_webhook_signature",
    "verify_timestamped_webhook_signature",
    "parse_decision_callback",
    "parse_enrollment_event",
    "parse_connection_event",
    "parse_decision_expired_event",
    "parse_decision_lifecycle_event",
    "DecisionClosedEvent",
    "DecisionExpiredEvent",
    "DecisionRequestedEvent",
    "ConnectionEvent",
    "EnrollmentEvent",
    "SIGNATURE_HEADER",
    "TIMESTAMPED_SIGNATURE_HEADER",
    "DEFAULT_SIGNATURE_TOLERANCE_SECONDS",
    "deterministic_key",
    "is_approved",
    "Decision",
    "DecisionAnswerSource",
    "DecisionMedia",
    "DecisionMediaLink",
    "DecisionMediaReference",
    "EndUserCallStatus",
    "EndUserMessageResult",
    "AuthorizationRule",
    "PlannedPhoneCall",
    "PhoneCallNotPlanned",
    "PhoneCallNotPlannedReason",
    "PhoneCallStatus",
    "DecisionType",
    "DecisionStatus",
    "CreatedDecisionStatus",
    "CreateDecisionResponse",
    "CancelDecisionResponse",
    "WebhookSecretResponse",
    "__version__",
]
