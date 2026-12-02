import email.message
import http.client
import io
import json
import unittest
import urllib.error
from unittest import mock

from pushary import PusharyError, PusharyServer
from pushary._polling import parse_retry_after_seconds
from pushary.adapters import DENIED_STOPPED, describe_answer

RUNAWAY_POLLS = 50
PENDING = {"decisionId": "d1", "status": "pending", "answered": False, "type": "confirm"}
APPROVED = {**PENDING, "status": "answered", "answered": True, "value": "yes"}
CANCELLED = {**PENDING, "status": "cancelled", "value": None}
STOPPED_MID_WAIT = {**CANCELLED, "handoffAction": "stop", "hint": "The user stopped this agent."}


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class FakeServer:
    def __init__(self, clock, polls, created=PENDING):
        self.clock = clock
        self.polls = polls
        self.created = created
        self.creates = []
        self.poll_times = []

    def urlopen(self, request, timeout=None):
        if request.get_method() == "POST":
            self.creates.append(json.loads(request.data))
            reply = self.created
        else:
            reply = self.polls[min(len(self.poll_times), len(self.polls) - 1)]
            self.poll_times.append(self.clock.now - 1000.0)
            if len(self.poll_times) > RUNAWAY_POLLS:
                raise AssertionError("runaway polling")
        if callable(reply):
            reply = reply(self.clock, timeout)
        if isinstance(reply, Exception):
            raise reply
        return io.BytesIO(json.dumps(reply).encode())


def http_error(status, retry_after=None):
    def reply(_clock, _timeout):
        headers = email.message.Message()
        if retry_after is not None:
            headers["Retry-After"] = retry_after
        return urllib.error.HTTPError("https://x", status, "", headers, io.BytesIO(b'{"error":"refused"}'))

    return reply


def long_poll(seconds):
    def reply(clock, _timeout):
        clock.now += seconds
        return PENDING

    return reply


def socket_timeout(clock, timeout):
    clock.now += timeout
    return TimeoutError("timed out")


class AskPollingTests(unittest.TestCase):
    def ask(self, polls, timeout_seconds, created=PENDING, **options):
        clock = FakeClock()
        self.server = FakeServer(clock, polls, created)
        with mock.patch("pushary.client.urllib.request.urlopen", self.server.urlopen), mock.patch(
            "pushary.decisions.time", clock
        ):
            return PusharyServer(api_key="pk_a.sk_b").decisions.ask(
                "Go?", timeout_seconds=timeout_seconds, **options
            )

    def test_keeps_waiting_for_the_same_decision_after_a_transient_failure(self):
        failures = {
            "network": urllib.error.URLError(ConnectionRefusedError("refused")),
            "reset": ConnectionResetError("reset"),
            "disconnected": http.client.RemoteDisconnected("closed"),
            "truncated": http.client.IncompleteRead(b""),
            "429": http_error(429),
            "500": http_error(500),
            "503": http_error(503),
        }
        for name, failure in failures.items():
            with self.subTest(name):
                result = self.ask([failure, APPROVED], 10)
                self.assertTrue(result["approved"])
                self.assertEqual(len(self.server.creates), 1)
                self.assertEqual(self.server.poll_times, [0, 0.5])

    def test_returns_the_pending_id_unapproved_when_failures_last_to_the_deadline(self):
        result = self.ask([urllib.error.URLError("down")], 10)
        self.assertEqual(
            (result["decisionId"], result["status"], result["answered"], result["approved"]),
            ("d1", "pending", False, False),
        )
        self.assertEqual(self.server.poll_times, [0, 0.5, 1.5, 3.5, 7.5])

    def test_caps_the_backoff_and_restarts_it_after_a_good_poll(self):
        down = urllib.error.URLError("down")
        self.assertTrue(self.ask([down] * 6 + [PENDING, down, APPROVED], 60)["approved"])
        self.assertEqual(self.server.poll_times, [0, 0.5, 1.5, 3.5, 7.5, 12.5, 17.5, 18.5, 19.0])

    def test_waits_for_retry_after(self):
        self.assertTrue(self.ask([http_error(429, "7"), APPROVED], 30)["approved"])
        self.assertEqual(self.server.poll_times, [0, 7])

    def test_retry_after_never_outlasts_the_deadline(self):
        result = self.ask([http_error(503, "3600")], 5)
        self.assertEqual((result["decisionId"], result["approved"]), ("d1", False))
        self.assertEqual(self.server.clock.now, 1005.0)

    def test_retries_when_one_request_times_out_before_the_ask_deadline(self):
        self.assertTrue(self.ask([socket_timeout, APPROVED], 120)["approved"])
        self.assertEqual(self.server.poll_times, [0, 65.5])

    def test_other_errors_raise_at_once_with_the_decision_id(self):
        for status in (400, 401, 403, 404):
            with self.subTest(status):
                with self.assertRaises(PusharyError) as raised:
                    self.ask([http_error(status)], 10)
                self.assertEqual(raised.exception.status, status)
                self.assertEqual(raised.exception.message, "refused")
                self.assertEqual(raised.exception.decision_id, "d1")
                self.assertEqual(self.server.poll_times, [0])

    def test_the_create_is_not_retried(self):
        with self.assertRaises(PusharyError) as raised:
            self.ask([APPROVED], 10, created=http_error(503))
        self.assertEqual(len(self.server.creates), 1)
        self.assertIsNone(raised.exception.decision_id)

    def test_polls_at_most_once_a_second_when_pending_comes_back_immediately(self):
        self.assertFalse(self.ask([PENDING], 3.5)["approved"])
        self.assertEqual(self.server.poll_times, [0, 1, 2, 3])

    def test_the_interval_includes_the_time_the_poll_took(self):
        self.ask([long_poll(0.25), APPROVED], 10)
        self.assertEqual(self.server.poll_times, [0, 1])

    def test_polls_again_straight_after_a_full_long_poll(self):
        self.ask([long_poll(50), APPROVED], 120)
        self.assertEqual(self.server.poll_times, [0, 50])

    def test_a_stopped_create_is_unapproved_and_never_polled(self):
        stopped = {**PENDING, "decisionId": "never-stored", "status": "stopped", "handoffAction": "stop"}
        result = self.ask([APPROVED], 30, created=stopped)
        self.assertEqual(
            (result["status"], result["answered"], result["value"], result["approved"]),
            ("stopped", False, None, False),
        )
        self.assertEqual((len(self.server.creates), self.server.poll_times), (1, []))

    def test_approval_url_is_requested_and_returned(self):
        link = "https://pushary.com/decide/d1?grant=g"
        result = self.ask([], 5, created={**APPROVED, "approvalUrl": link}, external_id="u", approval_url=True)
        self.assertIs(self.server.creates[0]["approvalUrl"], True)
        self.assertEqual(result["approvalUrl"], link)

    def test_approval_url_is_absent_by_default(self):
        self.assertNotIn("approvalUrl", self.ask([], 5, created=APPROVED))
        self.assertNotIn("approvalUrl", self.server.creates[0])


class StoppedWhileWaitingTests(unittest.TestCase):
    def ask(self, polls):
        clock = FakeClock()
        self.server = FakeServer(clock, polls)
        with mock.patch("pushary.client.urllib.request.urlopen", self.server.urlopen), mock.patch(
            "pushary.decisions.time", clock
        ):
            return PusharyServer(api_key="pk_a.sk_b").decisions.ask("Go?", timeout_seconds=30)

    def test_reports_stopped_unapproved_and_stops_polling(self):
        result = self.ask([STOPPED_MID_WAIT])
        self.assertEqual(
            (result["decisionId"], result["status"], result["answered"], result["value"], result["approved"]),
            ("d1", "stopped", False, None, False),
        )
        self.assertEqual(self.server.poll_times, [0])

    def test_a_plain_cancel_and_a_cancel_without_a_handoff_stay_cancelled(self):
        result = self.ask([CANCELLED])
        self.assertEqual((result["status"], result["approved"]), ("cancelled", False))

    def test_authorize_and_describe_answer_tell_the_agent_to_stop(self):
        clock = FakeClock()
        self.server = FakeServer(clock, [STOPPED_MID_WAIT])
        client = PusharyServer(api_key="pk_a.sk_b")
        with mock.patch("pushary.client.urllib.request.urlopen", self.server.urlopen), mock.patch(
            "pushary.decisions.time", clock
        ), mock.patch.object(client, "evaluate_authorization", return_value={
            "verdict": "requires_human", "policy": None, "reason": "No rule.", "authorizationId": None,
        }):
            result = client.authorize("refund.create", timeout_seconds=30)
        self.assertEqual((result["approved"], result["reason"]), (False, DENIED_STOPPED))
        self.assertEqual(describe_answer("confirm", self.ask([STOPPED_MID_WAIT])), DENIED_STOPPED)


class StoppedEvaluationTests(unittest.TestCase):
    REQUIRES_HUMAN = {"verdict": "requires_human", "policy": None, "reason": "No rule.", "authorizationId": None}

    def evaluate(self, reply):
        with mock.patch(
            "pushary.client.urllib.request.urlopen", lambda request, timeout=None: io.BytesIO(json.dumps(reply).encode())
        ):
            return PusharyServer(api_key="pk_a.sk_b").evaluate_authorization("refund.create")

    def test_passes_the_stop_through_to_a_caller_that_owns_its_own_approver(self):
        stopped = {**self.REQUIRES_HUMAN, "stopped": True, "handoffAction": "stop"}
        self.assertEqual(self.evaluate(stopped), stopped)

    def test_leaves_both_fields_absent_when_the_site_is_not_stopped(self):
        evaluation = self.evaluate(self.REQUIRES_HUMAN)
        self.assertNotIn("stopped", evaluation)
        self.assertNotIn("handoffAction", evaluation)


class RetryAfterTests(unittest.TestCase):
    def test_reads_seconds_dates_and_ignores_anything_else(self):
        now = 1_796_083_200.0
        cases = {
            "5": 5.0,
            "0": 0.0,
            "Tue, 01 Dec 2026 00:00:30 GMT": 30.0,
            "Mon, 30 Nov 2026 00:00:00 GMT": 0.0,
            "soon": None,
            "Dec GMT , 01": None,
            "": None,
            None: None,
        }
        for header, expected in cases.items():
            with self.subTest(header):
                self.assertEqual(parse_retry_after_seconds(header, now), expected)


if __name__ == "__main__":
    unittest.main()
