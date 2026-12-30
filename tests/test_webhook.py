"""Tests for webhook signature verification. No network."""

import hashlib
import hmac
import json
import unittest

from pushary import (
    DEFAULT_SIGNATURE_TOLERANCE_SECONDS,
    SIGNATURE_HEADER,
    TIMESTAMPED_SIGNATURE_HEADER,
    parse_connection_event,
    parse_decision_callback,
    parse_enrollment_event,
    verify_timestamped_webhook_signature,
    verify_webhook_signature,
)
from pushary.adapters import resolve_timestamped_pushary_callback


SECRET = "whsec_test_secret"


def sign(raw_body, secret=SECRET):
    body = raw_body if isinstance(raw_body, bytes) else raw_body.encode("utf-8")
    key = secret if isinstance(secret, bytes) else secret.encode("utf-8")
    return hmac.new(key, body, hashlib.sha256).hexdigest()


class VerifyWebhookSignatureTests(unittest.TestCase):
    def test_valid_signature_str_body(self):
        body = '{"decisionId":"d_1","value":"yes"}'
        self.assertTrue(verify_webhook_signature(body, sign(body), SECRET))

    def test_valid_signature_bytes_body(self):
        body = b'{"decisionId":"d_1","value":"yes"}'
        self.assertTrue(verify_webhook_signature(body, sign(body), SECRET))

    def test_str_and_bytes_body_agree(self):
        text = '{"a":1}'
        self.assertEqual(sign(text), sign(text.encode("utf-8")))

    def test_tampered_body_fails(self):
        body = '{"value":"yes"}'
        signature = sign(body)
        tampered = '{"value":"no"}'
        self.assertFalse(verify_webhook_signature(tampered, signature, SECRET))

    def test_wrong_secret_fails(self):
        body = '{"value":"yes"}'
        signature = sign(body, "another_secret")
        self.assertFalse(verify_webhook_signature(body, signature, SECRET))

    def test_missing_signature_returns_false(self):
        body = '{"value":"yes"}'
        self.assertFalse(verify_webhook_signature(body, None, SECRET))
        self.assertFalse(verify_webhook_signature(body, "", SECRET))

    def test_missing_secret_returns_false(self):
        body = '{"value":"yes"}'
        self.assertFalse(verify_webhook_signature(body, sign(body), ""))

    def test_length_mismatch_returns_false(self):
        body = '{"value":"yes"}'
        self.assertFalse(verify_webhook_signature(body, "abc123", SECRET))

    def test_non_ascii_signature_does_not_raise(self):
        body = '{"value":"yes"}'
        # A malicious header with multibyte characters must be rejected, not
        # raise, so it can never crash the receiver.
        self.assertFalse(verify_webhook_signature(body, "é" * 64, SECRET))

    def test_signature_header_constant(self):
        self.assertEqual(SIGNATURE_HEADER, "X-Pushary-Signature")


class ParseDecisionCallbackTests(unittest.TestCase):
    def test_parses_full_payload(self):
        body = (
            '{"correlationId":"c_1","answer":"yes","value":"yes",'
            '"answeredAt":"2026-07-17T00:00:00Z","context":"run_42"}'
        )
        parsed = parse_decision_callback(body)
        self.assertEqual(parsed["correlationId"], "c_1")
        self.assertEqual(parsed["answer"], "yes")
        self.assertEqual(parsed["value"], "yes")
        self.assertEqual(parsed["context"], "run_42")

    def test_value_defaults_to_answer_when_absent(self):
        parsed = parse_decision_callback('{"correlationId":"c_1","answer":"no"}')
        self.assertEqual(parsed["value"], "no")
        self.assertNotIn("context", parsed)

    def test_rejects_missing_fields(self):
        self.assertIsNone(parse_decision_callback('{"answer":"yes"}'))
        self.assertIsNone(parse_decision_callback('{"correlationId":"c_1"}'))

    def test_carries_answer_origin_from_a_call(self):
        parsed = parse_decision_callback(
            '{"correlationId":"c_1","answer":"no","answeredVia":"voice_call","note":"only after payday"}'
        )
        self.assertEqual(parsed["answeredVia"], "voice_call")
        self.assertEqual(parsed["note"], "only after payday")

    def test_carries_every_answer_origin_the_server_sends(self):
        for via in ("telegram", "teams", "windows_app", "linux_app", "partner_app", "partner_widget"):
            parsed = parse_decision_callback(json.dumps({"correlationId": "c_1", "answer": "yes", "answeredVia": via}))
            self.assertEqual(parsed["answeredVia"], via)

    def test_drops_unknown_or_malformed_answer_origin(self):
        for via in ('"carrier_pigeon"', "[1]", "{}", "3"):
            parsed = parse_decision_callback('{"correlationId":"c_1","answer":"no","answeredVia":%s,"note":4}' % via)
            self.assertNotIn("answeredVia", parsed)
            self.assertNotIn("note", parsed)

    def test_carries_who_answered(self):
        for answered_by in (
            {"kind": "end_user", "externalId": "customer-a"},
            {"kind": "fallback", "externalId": "manager-7"},
            {"kind": "fallback", "userId": "user_9"},
            {"kind": "partner_user", "partnerUserId": "user-123"},
        ):
            parsed = parse_decision_callback(json.dumps({"correlationId": "c_1", "answer": "yes", "answeredBy": answered_by}))
            self.assertEqual(parsed["answeredBy"], answered_by)

    def test_drops_an_unreadable_answerer(self):
        for answered_by in ({"kind": "end_user"}, {"kind": "end_user", "userId": "user_9"}, {"kind": "robot", "externalId": "x"}, {"kind": "fallback", "externalId": ""}, {"kind": "partner_user"}, {"kind": "partner_user", "partnerUserId": ""}, {"kind": "partner_user", "externalId": "x"}, "end_user", ["end_user"], None):
            parsed = parse_decision_callback(json.dumps({"correlationId": "c_1", "answer": "yes", "answeredBy": answered_by}))
            self.assertNotIn("answeredBy", parsed)

    def test_rejects_non_json(self):
        self.assertIsNone(parse_decision_callback("not json"))
        self.assertIsNone(parse_decision_callback("[1,2,3]"))


class ParseConnectionEventTests(unittest.TestCase):
    CONNECTED = {
        "event": "enrollment.connected",
        "eventId": "evt_2",
        "externalId": "customer_7",
        "channel": "mac",
        "occurredAt": "2026-12-08T10:00:00.000Z",
    }

    def test_parses_a_connect_and_a_disconnect(self):
        self.assertEqual(parse_connection_event(json.dumps({**self.CONNECTED, "later": True})), self.CONNECTED)
        disconnected = {**self.CONNECTED, "event": "enrollment.disconnected"}
        self.assertEqual(parse_connection_event(json.dumps(disconnected)), disconnected)

    def test_the_disconnect_parser_still_ignores_a_connect(self):
        self.assertIsNone(parse_enrollment_event(json.dumps(self.CONNECTED)))

    def test_returns_none_for_an_unknown_event_or_a_missing_field(self):
        self.assertIsNone(parse_connection_event(json.dumps({**self.CONNECTED, "event": "enrollment.paused"})))
        for field in self.CONNECTED:
            body = {key: value for key, value in self.CONNECTED.items() if key != field}
            self.assertIsNone(parse_connection_event(json.dumps(body)))
        self.assertIsNone(parse_connection_event("not json"))


class ParseEnrollmentEventTests(unittest.TestCase):
    EVENT = {
        "event": "enrollment.disconnected",
        "eventId": "evt_1",
        "externalId": "customer_7",
        "channel": "phone",
        "occurredAt": "2026-12-01T10:00:00.000Z",
    }

    def test_parses_text_and_bytes_and_drops_unknown_fields(self):
        body = json.dumps({**self.EVENT, "later": True})
        self.assertEqual(parse_enrollment_event(body), self.EVENT)
        self.assertEqual(parse_enrollment_event(body.encode("utf-8")), self.EVENT)

    def test_rejects_another_event_and_bad_fields(self):
        self.assertIsNone(parse_enrollment_event(json.dumps({**self.EVENT, "event": "enrollment.connected"})))
        for field in self.EVENT:
            self.assertIsNone(parse_enrollment_event(json.dumps({**self.EVENT, field: None})))
            self.assertIsNone(parse_enrollment_event(json.dumps({**self.EVENT, field: 7})))
        for body in ("not json", "null", "[1]", b"\xff"):
            self.assertIsNone(parse_enrollment_event(body))

    def test_never_mistaken_for_a_decision_callback(self):
        self.assertIsNone(parse_decision_callback(json.dumps(self.EVENT)))
        self.assertIsNone(parse_enrollment_event('{"correlationId":"c_1","answer":"yes"}'))


if __name__ == "__main__":
    unittest.main()


SIGNED_AT = 1_796_300_000
CALLBACK = '{"correlationId":"decision-1","answer":"yes","value":"yes"}'


def sign_timestamped(raw_body, at=SIGNED_AT, secret=SECRET):
    body = raw_body if isinstance(raw_body, bytes) else raw_body.encode("utf-8")
    digest = hmac.new(secret.encode("utf-8"), str(at).encode("ascii") + b"." + body, hashlib.sha256).hexdigest()
    return "t=%d,v1=%s" % (at, digest)


class TimestampedSignatureTests(unittest.TestCase):
    def test_header_names_and_default_tolerance(self):
        self.assertEqual(TIMESTAMPED_SIGNATURE_HEADER, "Pushary-Signature")
        self.assertEqual(SIGNATURE_HEADER, "X-Pushary-Signature")
        self.assertEqual(DEFAULT_SIGNATURE_TOLERANCE_SECONDS, 300)

    def test_accepts_a_signature_within_five_minutes_either_way(self):
        for drift in (0, 300, -300):
            self.assertTrue(verify_webhook_signature(CALLBACK, sign_timestamped(CALLBACK), SECRET, now_seconds=SIGNED_AT + drift))
        self.assertTrue(verify_webhook_signature(CALLBACK.encode("utf-8"), sign_timestamped(CALLBACK), SECRET, now_seconds=SIGNED_AT))

    def test_refuses_a_stale_or_future_timestamp_so_a_capture_cannot_be_replayed(self):
        self.assertFalse(verify_webhook_signature(CALLBACK, sign_timestamped(CALLBACK), SECRET, now_seconds=SIGNED_AT + 301))
        self.assertFalse(verify_webhook_signature(CALLBACK, sign_timestamped(CALLBACK), SECRET, now_seconds=SIGNED_AT - 301))
        self.assertTrue(verify_webhook_signature(CALLBACK, sign_timestamped(CALLBACK), SECRET, tolerance_seconds=3600, now_seconds=SIGNED_AT + 3000))

    def test_uses_the_clock_when_no_time_is_given(self):
        import time
        now = int(time.time())
        self.assertTrue(verify_webhook_signature(CALLBACK, sign_timestamped(CALLBACK, at=now), SECRET))
        self.assertFalse(verify_webhook_signature(CALLBACK, sign_timestamped(CALLBACK, at=now - 3600), SECRET))

    def test_refuses_a_changed_body_timestamp_or_secret(self):
        header = sign_timestamped(CALLBACK)
        moved = header.replace("t=%d" % SIGNED_AT, "t=%d" % (SIGNED_AT + 1))
        self.assertFalse(verify_webhook_signature(CALLBACK, moved, SECRET, now_seconds=SIGNED_AT))
        self.assertFalse(verify_webhook_signature(CALLBACK.replace("yes", "no"), header, SECRET, now_seconds=SIGNED_AT))
        self.assertFalse(verify_webhook_signature(CALLBACK, sign_timestamped(CALLBACK, secret="other"), SECRET, now_seconds=SIGNED_AT))

    def test_refuses_malformed_headers(self):
        for header in ("t=", "t=%d" % SIGNED_AT, "t=%d,v1=" % SIGNED_AT, "t=abc,v1=%s" % sign(CALLBACK), "t=-5,v1=%s" % sign(CALLBACK), "t=%d,garbage" % SIGNED_AT):
            self.assertFalse(verify_webhook_signature(CALLBACK, header, SECRET, now_seconds=SIGNED_AT), header)

    def test_refuses_unicode_digits_in_the_timestamp(self):
        for digits in ("\u00b2", "\u0661\u0662\u0663", "\uff11\uff12"):
            header = "t=%s,v1=%s" % (digits, sign(CALLBACK))
            self.assertFalse(verify_webhook_signature(CALLBACK, header, SECRET, now_seconds=SIGNED_AT), header)

    def test_accepts_a_header_with_leading_whitespace_like_the_node_sdk(self):
        header = "  " + sign_timestamped(CALLBACK)
        self.assertTrue(verify_webhook_signature(CALLBACK, header, SECRET, now_seconds=SIGNED_AT))
        self.assertFalse(verify_webhook_signature(CALLBACK, header, SECRET, now_seconds=SIGNED_AT + 301))

    def test_accepts_any_one_matching_v1(self):
        good = sign_timestamped(CALLBACK).split(",v1=")[1]
        header = "t=%d,v1=%s,v1=%s" % (SIGNED_AT, sign("unrelated"), good)
        self.assertTrue(verify_webhook_signature(CALLBACK, header, SECRET, now_seconds=SIGNED_AT))

    def test_the_body_only_header_ignores_the_clock_as_before(self):
        self.assertTrue(verify_webhook_signature(CALLBACK, sign(CALLBACK), SECRET, tolerance_seconds=0, now_seconds=0))


class StrictTimestampedSignatureTests(unittest.TestCase):
    def test_refuses_a_timestamp_longer_than_twelve_digits_without_raising(self):
        header = "t=%s,v1=x" % ("9" * 5000)
        self.assertFalse(verify_timestamped_webhook_signature(CALLBACK, header, SECRET, now_seconds=SIGNED_AT))
        self.assertFalse(verify_webhook_signature(CALLBACK, header, SECRET, now_seconds=SIGNED_AT))
        self.assertIsNone(resolve_timestamped_pushary_callback(CALLBACK, header, SECRET))

    def test_refuses_a_captured_body_only_value_replayed_in_the_timestamped_header(self):
        captured = sign(CALLBACK)
        self.assertTrue(verify_webhook_signature(CALLBACK, captured, SECRET, now_seconds=SIGNED_AT + 86400))
        self.assertFalse(verify_timestamped_webhook_signature(CALLBACK, captured, SECRET, now_seconds=SIGNED_AT + 86400))
        self.assertFalse(verify_timestamped_webhook_signature(CALLBACK, "  " + captured, SECRET, now_seconds=SIGNED_AT))

    def test_accepts_a_fresh_timestamped_signature(self):
        for drift in (0, 300, -300):
            self.assertTrue(verify_timestamped_webhook_signature(CALLBACK, sign_timestamped(CALLBACK), SECRET, now_seconds=SIGNED_AT + drift))
        self.assertTrue(verify_timestamped_webhook_signature(CALLBACK.encode("utf-8"), "  " + sign_timestamped(CALLBACK), SECRET, now_seconds=SIGNED_AT))
        self.assertTrue(verify_timestamped_webhook_signature(CALLBACK, sign_timestamped(CALLBACK), SECRET, tolerance_seconds=3600, now_seconds=SIGNED_AT + 3000))

    def test_refuses_a_stale_future_tampered_or_missing_signature(self):
        header = sign_timestamped(CALLBACK)
        self.assertFalse(verify_timestamped_webhook_signature(CALLBACK, header, SECRET, now_seconds=SIGNED_AT + 301))
        self.assertFalse(verify_timestamped_webhook_signature(CALLBACK, header, SECRET, now_seconds=SIGNED_AT - 301))
        self.assertFalse(verify_timestamped_webhook_signature(CALLBACK.replace("yes", "no"), header, SECRET, now_seconds=SIGNED_AT))
        self.assertFalse(verify_timestamped_webhook_signature(CALLBACK, sign_timestamped(CALLBACK, secret="other"), SECRET, now_seconds=SIGNED_AT))
        self.assertFalse(verify_timestamped_webhook_signature(CALLBACK, None, SECRET))
        self.assertFalse(verify_timestamped_webhook_signature(CALLBACK, header, "", now_seconds=SIGNED_AT))
        for malformed in ("t=", "t=%d" % SIGNED_AT, "t=%d,v1=" % SIGNED_AT, "v1=%s" % header.split(",v1=")[1]):
            self.assertFalse(verify_timestamped_webhook_signature(CALLBACK, malformed, SECRET, now_seconds=SIGNED_AT), malformed)

    def test_refuses_every_signature_when_the_tolerance_is_not_finite_and_non_negative(self):
        header = sign_timestamped(CALLBACK)
        for tolerance in (float("nan"), -1, float("inf")):
            self.assertFalse(verify_timestamped_webhook_signature(CALLBACK, header, SECRET, tolerance_seconds=tolerance, now_seconds=SIGNED_AT + 86400), tolerance)
            self.assertFalse(verify_timestamped_webhook_signature(CALLBACK, header, SECRET, tolerance_seconds=tolerance, now_seconds=SIGNED_AT), tolerance)
        self.assertTrue(verify_timestamped_webhook_signature(CALLBACK, header, SECRET, tolerance_seconds=0, now_seconds=SIGNED_AT))

    def test_refuses_a_repeated_timestamp_or_a_part_without_a_value(self):
        header = sign_timestamped(CALLBACK)
        stale = "t=%d" % (SIGNED_AT - 86400)
        self.assertFalse(verify_timestamped_webhook_signature(CALLBACK, header + "," + stale, SECRET, now_seconds=SIGNED_AT))
        self.assertFalse(verify_timestamped_webhook_signature(CALLBACK, stale + "," + header, SECRET, now_seconds=SIGNED_AT))
        self.assertFalse(verify_timestamped_webhook_signature(CALLBACK, header + ",garbage", SECRET, now_seconds=SIGNED_AT))
        self.assertTrue(verify_timestamped_webhook_signature(CALLBACK, header + ",v0=ignored", SECRET, now_seconds=SIGNED_AT))
