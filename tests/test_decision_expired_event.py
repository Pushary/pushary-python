import json
import unittest

from pushary import parse_connection_event, parse_decision_callback, parse_decision_expired_event

EXPIRED = {
    "event": "decision.expired",
    "eventId": "evt_expired_d-1",
    "decisionId": "d-1",
    "externalId": "user-1",
    "occurredAt": "2026-12-25T20:00:00.000Z",
}


class DecisionExpiredEventTests(unittest.TestCase):
    def test_reads_an_expired_question_and_no_other_reader_takes_it_for_an_answer(self):
        body = json.dumps(EXPIRED)
        self.assertEqual(parse_decision_expired_event(body), EXPIRED)
        self.assertIsNone(parse_decision_callback(body))
        self.assertIsNone(parse_connection_event(body))

    def test_refuses_a_body_with_a_missing_field(self):
        for field in EXPIRED:
            with self.subTest(field=field):
                self.assertIsNone(parse_decision_expired_event(json.dumps({**EXPIRED, field: None})))

    def test_refuses_a_body_that_is_not_an_event(self):
        for body in ("", "[]", "null", "{", b"\xff"):
            with self.subTest(body=body):
                self.assertIsNone(parse_decision_expired_event(body))


if __name__ == "__main__":
    unittest.main()
