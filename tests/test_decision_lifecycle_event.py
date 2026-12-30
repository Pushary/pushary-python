import json
import unittest

from pushary import (
    parse_connection_event,
    parse_decision_callback,
    parse_decision_expired_event,
    parse_decision_lifecycle_event,
)

REQUESTED = {
    "event": "decision.requested",
    "eventId": "evt_requested_d-1",
    "decisionId": "d-1",
    "externalId": "user-1",
    "occurredAt": "2026-12-30T12:00:00.000Z",
    "expiresAt": "2026-12-30T13:00:00.000Z",
}
CLOSED = {
    "event": "decision.closed",
    "eventId": "evt_closed_d-1",
    "decisionId": "d-1",
    "externalId": "user-1",
    "occurredAt": "2026-12-30T12:05:00.000Z",
    "outcome": "answered",
}


class DecisionLifecycleEventTests(unittest.TestCase):
    def test_reads_both_events_and_no_other_reader_takes_them_for_an_answer(self):
        for event in (REQUESTED, {**REQUESTED, "expiresAt": None}, CLOSED, {**CLOSED, "outcome": "expired"}):
            with self.subTest(event=event):
                body = json.dumps(event)
                self.assertEqual(parse_decision_lifecycle_event(body), event)
                self.assertIsNone(parse_decision_callback(body))
                self.assertIsNone(parse_decision_expired_event(body))
                self.assertIsNone(parse_connection_event(body))

    def test_refuses_a_body_with_a_missing_field(self):
        for event in (REQUESTED, CLOSED):
            for field in event:
                with self.subTest(event=event["event"], field=field):
                    body = {key: value for key, value in event.items() if key != field}
                    self.assertIsNone(parse_decision_lifecycle_event(json.dumps(body)))

    def test_refuses_an_unknown_outcome_and_a_body_that_is_not_an_event(self):
        for outcome in ("yes", "approved", "", None, []):
            self.assertIsNone(parse_decision_lifecycle_event(json.dumps({**CLOSED, "outcome": outcome})))
        for body in ("", "[]", "null", "{", b"\xff"):
            self.assertIsNone(parse_decision_lifecycle_event(body))


if __name__ == "__main__":
    unittest.main()
