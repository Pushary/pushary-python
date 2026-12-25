"""Tests for authorization rules and the dry run. No network."""

import io
import json
import unittest
import urllib.error
from unittest import mock

from pushary import AuthorizationRulesResource, PusharyError, PusharyServer
from pushary.client import DEFAULT_BASE_URL

VALID_KEY = "pk_live_abc.sk_live_xyz"

STORED_RULE = {
    "id": "rule/1",
    "toolPattern": "refund.create",
    "effect": "allow",
    "conditions": [{"parameter": "amount", "operator": "lt", "value": 50}],
    "description": None,
    "externalId": None,
    "enabled": True,
    "createdAt": "2026-12-08T10:00:00.000Z",
    "updatedAt": "2026-12-08T10:00:00.000Z",
}


class Recorder:
    def __init__(self, result):
        self.calls = []
        self.result = result

    def __call__(self, method, path, *, body=None, params=None, timeout_seconds=None):
        self.calls.append({"method": method, "path": path, "body": body, "params": params})
        return self.result

    @property
    def last(self):
        return self.calls[-1]


def _http_error(status, payload):
    def fake_urlopen(request, timeout=None):
        raise urllib.error.HTTPError(
            url=request.full_url,
            code=status,
            msg="error",
            hdrs=None,
            fp=io.BytesIO(json.dumps(payload).encode("utf-8")),
        )

    return fake_urlopen


class AuthorizationRulesResourceTests(unittest.TestCase):
    def test_client_exposes_the_resource(self):
        client = PusharyServer(api_key=VALID_KEY)
        self.assertIsInstance(client.authorization_rules, AuthorizationRulesResource)

    def test_list_returns_rules(self):
        recorder = Recorder({"rules": [STORED_RULE]})
        rules = AuthorizationRulesResource(recorder).list()
        self.assertEqual(recorder.last["method"], "GET")
        self.assertEqual(recorder.last["path"], "/authorization-rules")
        self.assertEqual(rules, [STORED_RULE])

    def test_list_asks_for_every_rule_by_default(self):
        recorder = Recorder({"rules": []})
        AuthorizationRulesResource(recorder).list()
        self.assertIsNone(recorder.last["params"])

    def test_list_filters_to_one_end_user(self):
        alice_rule = {**STORED_RULE, "externalId": "alice"}
        recorder = Recorder({"rules": [alice_rule]})
        rules = AuthorizationRulesResource(recorder).list(external_id="alice")
        self.assertEqual(recorder.last["params"], {"externalId": "alice"})
        self.assertEqual(rules[0]["externalId"], "alice")

    def test_create_sends_the_end_user(self):
        recorder = Recorder({"rule": {**STORED_RULE, "externalId": "alice"}})
        rule = AuthorizationRulesResource(recorder).create("refund.create", "deny", external_id="alice")
        self.assertEqual(recorder.last["body"]["externalId"], "alice")
        self.assertEqual(rule["externalId"], "alice")

    def test_create_without_an_end_user_sends_none(self):
        recorder = Recorder({"rule": STORED_RULE})
        AuthorizationRulesResource(recorder).create("refund.create", "deny")
        self.assertNotIn("externalId", recorder.last["body"])

    def test_list_tolerates_missing_rules(self):
        self.assertEqual(AuthorizationRulesResource(Recorder({})).list(), [])

    def test_create_posts_the_rule_and_returns_it(self):
        recorder = Recorder({"rule": STORED_RULE})
        rule = AuthorizationRulesResource(recorder).create(
            "refund.create",
            "allow",
            [{"parameter": "amount", "operator": "lt", "value": 50}],
            description="Small refunds",
        )
        self.assertEqual(recorder.last["method"], "POST")
        self.assertEqual(recorder.last["path"], "/authorization-rules")
        self.assertEqual(
            recorder.last["body"],
            {
                "toolPattern": "refund.create",
                "effect": "allow",
                "conditions": [{"parameter": "amount", "operator": "lt", "value": 50}],
                "description": "Small refunds",
            },
        )
        self.assertEqual(rule, STORED_RULE)

    def test_create_without_conditions_sends_an_empty_list(self):
        recorder = Recorder({"rule": STORED_RULE})
        AuthorizationRulesResource(recorder).create("refund.create", "deny")
        self.assertEqual(recorder.last["body"]["conditions"], [])
        self.assertNotIn("description", recorder.last["body"])

    def test_create_sends_answer_time_and_call_on_a_rule_that_asks(self):
        recorder = Recorder({"rule": STORED_RULE})
        AuthorizationRulesResource(recorder).create(
            "refund.create", "require_approval", expires_in_seconds=1800, call_after_seconds=300
        )
        self.assertEqual(recorder.last["body"]["expiresInSeconds"], 1800)
        self.assertEqual(recorder.last["body"]["callAfterSeconds"], 300)

    def test_create_sends_the_fallback_team_and_delay(self):
        recorder = Recorder({"rule": STORED_RULE})
        team = {"targetKind": "role", "targetRole": "admin"}
        AuthorizationRulesResource(recorder).create(
            "refund.create", "require_approval", fallback_after_seconds=600, fallback_team=team
        )
        self.assertEqual(recorder.last["body"]["fallbackAfterSeconds"], 600)
        self.assertEqual(recorder.last["body"]["fallbackTeam"], team)

    def test_create_and_update_send_the_device_check(self):
        recorder = Recorder({"rule": STORED_RULE})
        rules = AuthorizationRulesResource(recorder)
        rules.create("refund.create", "require_approval", require_device_unlock=True)
        self.assertIs(recorder.last["body"]["requireDeviceUnlock"], True)
        rules.update("rule-1", tool_pattern="refund.create", effect="require_approval", conditions=[], require_device_unlock=True)
        self.assertIs(recorder.last["body"]["requireDeviceUnlock"], True)
        rules.create("refund.create", "require_approval")
        self.assertNotIn("requireDeviceUnlock", recorder.last["body"])

    def test_update_keeps_the_fallback_when_given(self):
        recorder = Recorder({"rule": STORED_RULE})
        AuthorizationRulesResource(recorder).update(
            "rule-1", tool_pattern="refund.create", effect="require_approval", conditions=[], fallback_after_seconds=300
        )
        self.assertEqual(recorder.last["body"]["fallbackAfterSeconds"], 300)
        self.assertNotIn("fallbackTeam", recorder.last["body"])

    def test_create_leaves_timing_out_when_not_given(self):
        recorder = Recorder({"rule": STORED_RULE})
        AuthorizationRulesResource(recorder).create("refund.create", "require_approval")
        self.assertNotIn("expiresInSeconds", recorder.last["body"])
        self.assertNotIn("callAfterSeconds", recorder.last["body"])
        self.assertNotIn("fallbackAfterSeconds", recorder.last["body"])
        self.assertNotIn("fallbackTeam", recorder.last["body"])

    def test_update_replaces_the_rule_with_its_timing(self):
        recorder = Recorder({"rule": STORED_RULE})
        AuthorizationRulesResource(recorder).update(
            "rule/1", tool_pattern="refund.create", effect="require_approval", conditions=[], expires_in_seconds=600
        )
        self.assertEqual(
            recorder.last["body"],
            {"toolPattern": "refund.create", "effect": "require_approval", "conditions": [], "expiresInSeconds": 600},
        )

    def test_update_sends_only_what_changed_to_the_escaped_id(self):
        recorder = Recorder({"rule": {**STORED_RULE, "enabled": False}})
        rule = AuthorizationRulesResource(recorder).update("rule/1", enabled=False)
        self.assertEqual(recorder.last["method"], "PATCH")
        self.assertEqual(recorder.last["path"], "/authorization-rules/rule%2F1")
        self.assertEqual(recorder.last["body"], {"enabled": False})
        self.assertFalse(rule["enabled"])

    def test_update_can_clear_the_description(self):
        recorder = Recorder({"rule": STORED_RULE})
        AuthorizationRulesResource(recorder).update("rule/1", description=None)
        self.assertEqual(recorder.last["body"], {"description": None})

    def test_update_replaces_the_rule(self):
        recorder = Recorder({"rule": STORED_RULE})
        AuthorizationRulesResource(recorder).update(
            "rule/1", tool_pattern="refund.create", effect="deny", conditions=[]
        )
        self.assertEqual(
            recorder.last["body"],
            {"toolPattern": "refund.create", "effect": "deny", "conditions": []},
        )

    def test_delete_deletes_the_escaped_id(self):
        recorder = Recorder({"deleted": True, "id": "rule/1"})
        result = AuthorizationRulesResource(recorder).delete("rule/1")
        self.assertEqual(recorder.last["method"], "DELETE")
        self.assertEqual(recorder.last["path"], "/authorization-rules/rule%2F1")
        self.assertEqual(result, {"deleted": True, "id": "rule/1"})


class AuthorizationRuleErrorTests(unittest.TestCase):
    def _create_failure(self, status, payload):
        client = PusharyServer(api_key=VALID_KEY)
        with mock.patch("pushary.client.urllib.request.urlopen", _http_error(status, payload)):
            with self.assertRaises(PusharyError) as ctx:
                client.authorization_rules.create("refund.create", "allow")
        return ctx.exception

    def test_invalid_rule_is_a_400_with_the_problem(self):
        payload = {"error": "effect must be one of allow, deny, require_approval", "problem": "effect_invalid"}
        error = self._create_failure(400, payload)
        self.assertEqual(error.status, 400)
        self.assertEqual(error.body, payload)

    def test_rule_limit_is_a_409(self):
        error = self._create_failure(409, {"error": "A site may hold at most 200 authorization rules."})
        self.assertEqual(error.status, 409)
        self.assertIn("200", str(error))

    def test_plan_without_rules_is_a_403(self):
        error = self._create_failure(403, {"error": "Authorization rules require the Partner plan"})
        self.assertEqual(error.status, 403)


class DryRunTests(unittest.TestCase):
    def _send(self, **kwargs):
        captured = {}

        def fake_urlopen(request, timeout=None):
            captured["url"] = request.full_url
            captured["body"] = json.loads(request.data.decode("utf-8"))
            return _Resp({"verdict": "allow", "policy": "refund.create", "reason": "ok", "authorizationId": None, "dryRun": True})

        client = PusharyServer(api_key=VALID_KEY)
        with mock.patch("pushary.client.urllib.request.urlopen", fake_urlopen):
            result = client.evaluate_authorization("refund.create", parameters={"amount": 20}, **kwargs)
        return captured, result

    def test_dry_run_reaches_the_wire(self):
        captured, result = self._send(dry_run=True)
        self.assertEqual(captured["url"], f"{DEFAULT_BASE_URL}/authorize")
        self.assertEqual(captured["body"], {"toolName": "refund.create", "parameters": {"amount": 20}, "dryRun": True})
        self.assertTrue(result["dryRun"])

    def test_normal_evaluation_sends_no_dry_run(self):
        captured, _ = self._send()
        self.assertNotIn("dryRun", captured["body"])


class _Resp:
    def __init__(self, payload):
        self._body = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


if __name__ == "__main__":
    unittest.main()
