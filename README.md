# pushary

Let your users approve what your Python AI agent does, from their phone. They get a push titled with your product name, tap Approve or Deny, and your code gets the answer.

Works with any Python 3.9+ agent, with no dependencies. Recipes below cover StepFun, Agno, Dify, Microsoft Agent Framework, Haystack, Strands Agents and LlamaIndex Workflows.

<p align="center">
  <img src="https://pushary.com/press/readme/builder-approval-light.png" alt="An AI finance agent asks its user on their phone to approve sending $300 to a vendor, with Approve, Deny and Deny with note" width="720" />
</p>

[Try an approval in your browser, no account needed](https://pushary.com/try?utm_source=github&utm_medium=readme&utm_campaign=readme_aeo_dec3&utm_content=pushary-python) · [Embed docs](https://pushary.com/docs/agents/embed?utm_source=github&utm_medium=readme&utm_campaign=readme_aeo_dec3&utm_content=pushary-python)

## Questions this answers

- **How do I add a human approval step to my Python agent?** Connect each user's phone once with `enroll()`, then call `decisions.ask()` when the agent needs a yes. Your code gets the answer.
- **Do my users need a Pushary account?** No. They install the free Pushary app and open your link once. They never sign up or pay.
- **What happens if the user doesn't answer?** A denial, an expired question or no answer at all gives `approved` as `False`.
- **Can Pushary call my user if they miss the push?** Yes, with a full-access key, once you turn on calls and they opt in. Pushary phones them, reads the approval and records their spoken yes or no. See [Ring the end user when nobody answers](#ring-the-end-user-when-nobody-answers).
- **Can I see who approved what?** Yes. Pushary keeps the decision record and an [audit log](https://pushary.com/docs/agents/audit-log?utm_source=github&utm_medium=readme&utm_campaign=readme_aeo_dec3&utm_content=pushary-python).
- **Can I try it before signing up?** Yes. The [browser demo](https://pushary.com/try?utm_source=github&utm_medium=readme&utm_campaign=readme_aeo_dec3&utm_content=pushary-python) needs no account. Asking your own users needs a Pushary Partner plan, from $99 a month.

Human-in-the-loop (HITL) for AI agents. Your agent asks, and a person approves or answers on their phone by push notification.

This is the Python counterpart of the `@pushary/server` SDK. It is zero
dependency (Python standard library only) and targets Python 3.9 and newer.

## What you need

- A Pushary Partner plan, from $99 a month. [Start the trial](https://pushary.com/sign-up?from=agent&plan=partner&utm_source=github&utm_medium=oss-adapter&utm_campaign=pushary-python&utm_content=partner-start).
- An API key from [Partner onboarding](https://pushary.com/onboarding/partner?utm_source=github&utm_medium=oss-adapter&utm_campaign=pushary-python&utm_content=partner-start), set as `PUSHARY_API_KEY`.
- Your users install the free Pushary app ([iPhone](https://apps.apple.com/us/app/pushary/id6785677563), [Android](https://play.google.com/store/apps/details?id=com.pushary.app)). They never sign up or pay.
- No phone at hand? Test with a [sandbox key](https://pushary.com/docs/agents/embed-testing?utm_source=github&utm_medium=oss-adapter&utm_campaign=pushary-python&utm_content=guide#api-sandbox) in place of the live one. Any plan or trial can make one. A simulator answers right away, with yes or the first option, and nobody gets a notification. Leave out the `enroll` call: a sandbox key can't connect a customer. Signed callbacks need a live key.
- For [personal reminders](#personal-reminders) on your own phone: the Agent, Agent Pro or Team plan. All plans are on the [pricing page](https://pushary.com/pricing?utm_source=github&utm_medium=oss-adapter&utm_campaign=pushary-python&utm_content=readme).

## What your users get

1. They open the link from `enroll()` once. It shows your product's name and logo and connects their phone.
2. When your agent calls `decisions.ask()`, a push notification titled with your product name arrives, such as **Acme needs your approval**. On iPhone, yes or no works from the lock screen. Choices and typed answers open the app.
3. Your code gets the answer. A denial, an expired question or no answer at all gives `approved` as `False`.
4. If they miss the push and you turned on calls, Pushary phones them and reads the approval. A spoken yes or no reaches your code like a tap. See [Ring the end user when nobody answers](#ring-the-end-user-when-nobody-answers).

Pushary hosts the phone delivery, the decision record, the webhooks and the [audit log](https://pushary.com/docs/agents/audit-log?utm_source=github&utm_medium=oss-adapter&utm_campaign=pushary-python&utm_content=readme). Your app keeps its own sign-in, the `external_id` for each user and the action itself.

Use the same `external_id` when you connect a customer, ask them a question, or erase their data. It must contain at least one non-space character and fit within 256 UTF-16 code units. Spaces around an otherwise valid ID are part of the ID. An emoji can count as two units.

## Installation

```bash
pip install pushary
```

## API key

The SDK needs your full API key (`pk_xxx.xxx`), which includes the secret
half. Never expose it in client-side code. Get your key from
[Partner onboarding](https://pushary.com/onboarding/partner?utm_source=github&utm_medium=oss-adapter&utm_campaign=pushary-python&utm_content=partner-start).

```python
import os
from pushary import PusharyServer

pushary = PusharyServer(api_key=os.environ["PUSHARY_API_KEY"])
```

## Quick start: two calls

Connect a user's phone once, then ask them whenever your agent needs a yes.

```python
# 1. Once per user: connect their phone. They need no account. Show them the link.
enrolled = pushary.enroll("user_123")
# Render enrolled["universalLink"] as a button or QR. One tap turns on approvals.

# 2. Ask that person and wait for the answer. approved is True only for a yes.
decision = pushary.decisions.ask(
    question="Issue a $50 refund?",
    external_id="user_123",
    type="confirm",  # confirm | select | input
)
if decision["approved"]:
    issue_refund()
```

`ask` creates a fresh decision per call and waits
until the person answers or the deadline passes (default 55 seconds). `approved` is true only when the person actually said yes, so a
declined, expired, or unanswered decision safely blocks the action. For longer
waits or your own resume logic, use `create` plus a webhook or `get` below.

### Options for the connect link

`enroll` takes these keyword arguments (2.23.0 or later):

```python
enrolled = pushary.enroll(
    "user_123:cafe-milano",
    label="Café Milano",      # shown beside your company name in the phone app
    confirm_device=True,      # the device waits until you confirm it
    expires_in_seconds=600,   # 60 to 86400, default 86400
)
```

Use `label` when one person approves for more than one business. Give each
business its own end user ID and use it for that business's links and decisions.
A second link for the same ID on the same phone only renames the connection.
Two IDs stay connected side by side in the phone app. A browser holds one
connection to your product, so the second link moves it to that business.
The label is one line of up to 60 characters.
Anything else raises a `PusharyError` with status 400. Older app
versions do not show it. `phone` offers the user's number to them in the app, unconfirmed.

A device that opened a `confirm_device` link receives nothing until your backend
confirms it over REST, with the same API key:

- `GET https://pushary.com/api/v1/server/end-users/{externalId}/devices` lists the devices.
- `POST https://pushary.com/api/v1/server/end-users/{externalId}/devices/{deviceId}/confirm` confirms one.

An `expires_in_seconds` outside 60 to 86400 is ignored and the link lasts 24
hours. `enrolled["expiresInSeconds"]` says how long it really lasts.

## Framework recipes

### StepFun

[Require customer approval before a Step 5 tool releases an order](examples/stepfun/README.md).
Persists the model proposal and tool-call IDs across worker restarts, uses one-use
execution permits, and includes a runnable offline demonstration.

### Agno

[Persist an Agno workflow pause and resume after customer phone approval](examples/agno/README.md).

### Dify

[Pause a Dify workflow, request customer phone approval, and resume its native form](examples/dify/README.md).
The backend effect stays behind a one-use permit. Includes native-engine offline
checks, setup instructions and a local-order demo; live deployment validation is required.

### Microsoft Agent Framework

[Pause an order workflow, request customer phone approval, and restore its native
checkpoint in a new worker](examples/microsoft/README.md). Uses the existing SDK
and one-use execution permits; includes offline failure checks and a local-order demo.

### Haystack

[Install the Haystack component](https://github.com/Pushary/pushary-haystack) to
protect an application-owned action with customer phone approval and one-use
execution permits. Includes a serialized-pipeline restart demo and offline checks.

### Strands Agents

[Pause a Strands tool call, request customer approval, and resume after a worker restart](examples/strands/README.md).
The reusable hook uses native interrupts and snapshots with this SDK. Its runnable
checks cover changed actions, denial, retries, concurrent workers, and crash recovery.

### LlamaIndex Workflows

[Pause an application action for a phone decision and restore its native context in a new worker](examples/llamaindex/README.md).
Includes a reusable workflow, a phone demonstration, and offline restart/failure checks.

## Human-in-the-loop decisions

A decision asks one of your end-users to approve something and then lets your
product resume once they answer. Use it for the moments where a human should be
in the loop: releasing funds, sending an outbound message, running a
destructive action, or confirming an AI-proposed change.

The flow has three parts:

1. Create a decision and notify the end-user.
2. Resume when they answer, either by handling the webhook or by polling.
3. Optionally answer or cancel on their behalf from your own surface.

### Create a decision

By default `create` is async: it returns right away with a `decisionId` and a
`pollUrl`, which suits serverless functions that cannot hold a request open
while a human decides. Pass `wait=True` to block for up to about 55 seconds in
case the human answers quickly.

Always pass `idempotency_key` so a retried call does not ask the same human
twice.

```python
decision = pushary.decisions.create(
    "Approve the $4,200 payout to Acme Corp?",
    type="confirm",
    external_id="user_123",
    agent_name="Billing Agent",
    context="Invoice INV-8842, net-30, first payout to this vendor.",
    callback_url="https://your-app.com/webhooks/pushary",
    expires_in_seconds=3600,
    wait=True,
    timeout_seconds=50,
    idempotency_key="payout-INV-8842",
)

if decision["answered"]:
    print("Resolved fast:", decision["value"])
else:
    print("Still pending, poll:", decision["pollUrl"])
```

For a multiple choice decision, pass `type="select"` with at least two
`options`. For free text, pass `type="input"` and an optional `placeholder`.

```python
decision = pushary.decisions.create(
    "Which shipping speed should we book?",
    type="select",
    options=["Standard", "Express", "Overnight"],
    external_id="user_123",
)
```

### Images and video

On the Partner plan a decision can carry up to two images and one video
(2.19.0 or later). `upload_media` reserves an upload, PUTs the bytes to the
signed storage URL and returns `{"id", "label"}`. Pass a path or bytes.

```python
still = pushary.decisions.upload_media("spring-sale.png", content_type="image/png", label="Feed creative")
cut = pushary.decisions.upload_media("spring-sale-15s.mp4", content_type="video/mp4", label="15 second cut")

result = pushary.decisions.ask(
    "Publish the Spring Sale ad to Instagram, budget $200?",
    external_id="user_123",
    images=[still],
    video=cut,
)
```

Images are PNG, JPEG or WebP up to 2 MiB. Video is MP4, WebM or QuickTime up
to 32 MiB. Files expire 48 hours after upload. `get` returns signed links under
`media` while the decision is pending or answered; they are bearer links, so
keep them out of logs. A refused reservation raises `PusharyError` with the
server's code in `body["code"]`, for example `media_budget_exhausted`.

### Poll for the answer

If you did not wait, or the wait window closed before the human answered, poll
for the outcome. Pass `wait=N` to long-poll for up to N seconds so the call
returns as soon as they answer rather than on your next loop.

```python
result = pushary.decisions.get(decision["decisionId"], wait=50)

if result["status"] == "answered":
    print("Answer:", result["value"])
elif result["status"] == "expired":
    print("The decision expired before anyone answered.")
```

### When the agent was stopped

If the workspace kill switch is on, `create` and `ask` return `status` `"stopped"`
with `answered` False. No decision was opened and nobody was asked. The
`decisionId` in that result names nothing: do not poll, answer or cancel it, and do
not park a run on a callback. `ask` returns at once and `approved` is False. End the
turn.

```python
decision = pushary.decisions.create("Refund order 42?", external_id="user_123")
if decision["status"] == "stopped":
    raise RuntimeError(decision["hint"])
```

The type is `CreatedDecisionStatus`. When you upgrade, an exhaustive `match` over a
`create` or `ask` status needs a new case, and a variable, field or parameter typed
`DecisionStatus` that receives that status must become `CreatedDecisionStatus`. `get`
never returns it and keeps `DecisionStatus`. A `get` with `wait`, on a decision that
was open when the agent was stopped, can return `cancelled` with `handoffAction`
`"stop"`. Since 2.6.1, with a Pushary server from this deploy onward, an `ask`
that was waiting when the agent was stopped returns `"stopped"` too, so the gate,
`protect`, `authorize` and `describe_answer` tell the agent to end its turn instead
of reporting that nobody answered. The `decisionId` in that `ask` result names the
decision that was cancelled; `authorize` returns `decisionId` None for any stopped
ask. `evaluate_authorization` on a stopped
site returns "requires_human" with `stopped` True and `handoffAction` "stop": if
you send "requires_human" to your own approver, stop instead.

### Ring the end user when nobody answers

Since 2.9.0, with a Pushary server from 2.11.0 onward. If you turned on phone calls in
**Calls**, an unanswered decision can ring the end user, once they turned calls on in
the Pushary app and confirmed their number. Without `escalate`, your Calls settings
apply. `escalate={"call": False}` never calls. `escalate={"call": {"afterSeconds": 120}}`
rings that many seconds after the decision opens (60 to 3,600). Only a full-access key
can ask for a call: a bound or agent key may send only `{"call": False}`, and
without `escalate` it never calls.

The call opens with "Hi Sam, this is Pushary calling for Acme." and asks about yes-or-no decisions (`type="confirm"`). Acme is your brand name, and no call rings until you confirm that name on the Calls page. Calls speak English, German, French or Dutch and reach the countries listed on [pushary.com/calls](https://pushary.com/calls?utm_source=github&utm_medium=oss-adapter&utm_campaign=pushary-python&utm_content=readme). Partner Launch, Growth and Scale include 30, 300 and 1,000 call minutes a month; past that, calls are metered up to a monthly spend cap you set. Calls start once your Partner plan is paid. During the trial your users can still turn calls on and take the free test call. Outside the end user's calling hours (8 to 21 by default) a call waits for the next window if the decision is still open then, and past their daily call limit it does not ring. With about 20 seconds of ringing and up to 3 minutes of talk after the delay, keep the decision open, and keep waiting for its answer, for at least 6 minutes after it opens.

```python
decision = pushary.decisions.create(
    "Refund 240 EUR to order 1182?",
    external_id="user-123",
    escalate={"call": {"afterSeconds": 120}},
    idempotency_key="refund-1182",
)
decision.get("phoneCall")            # {"status": "planned", "ringsAt": "..."}
decision.get("phoneCallNotPlanned")  # or {"reason": "no_confirmed_number"}, for example

status = pushary.end_users.call_status("user-123")
# {"callsOn": True, "numberConfirmed": True, "country": "DE"}
```

On a Partner tier, `escalate` is part of the idempotency key's payload: a retry with
a different `escalate` is refused with 409. An answer given on a call has `answeredVia` set to
`"voice_call"` on `get()`, on the `ask()` result and in the callback. When the end user
says yes with a condition, the decision is recorded as a deny and `note` carries their
words. `call_status` never returns the number, and raises a 404 `PusharyError` for an
end user who never connected.

### Ask a fallback person when the end user does not answer

Since 2.16.0. `fallback` sends the same question as a push to someone else if the end
user has not answered after `afterSeconds` (60 to 86,400, less than the answer time).
Name one end user who connected a device on your site, or a team target. Whoever
answers first decides. Without `afterSeconds`, the matching rule's fallback delay
applies. A full-access key can send either target. A key bound to one end user
can send a `team` fallback but not an `externalId`.

```python
decision = pushary.decisions.create(
    "Refund 240 EUR to order 1182?",
    external_id="user-123",
    fallback={"externalId": "manager-7", "afterSeconds": 600},
)
# decision["fallback"]: {"status": "scheduled", "afterSeconds": 600, "sendsAt": ..., "externalId": "manager-7"}

later = pushary.decisions.get(decision["decisionId"])
# later["answeredBy"]: {"kind": "end_user", ...}, {"kind": "fallback", "externalId" or "userId": ...}
#   or {"kind": "partner_user", "partnerUserId": ...} after decisions.answer(..., answered_by=...)
```

A team target is `{"team": {"targetKind": "role", "targetRole": "admin"}}`. Your events
URL gets `decision.fallback_sent`, or `decision.fallback_undeliverable` when nobody can
receive it and the question stays with the end user.

### Answer or cancel on their behalf

If your own interface collected the answer, record it so any waiting call
resolves. Pushary records it as coming from your app (`partner_app`). Pass
`answered_by` with your own id for the signed-in user who chose it; reads and
webhooks then return `answeredBy: {"kind": "partner_user", "partnerUserId": ...}`.
Cancel a decision to close it when it is no longer needed.

```python
pushary.decisions.answer(decision["decisionId"], "yes", answered_by="user-123")

pushary.decisions.cancel(decision["decisionId"])
```

### Send an end user a message

Send one of your end users a plain message, with no question attached. Requires the Partner plan and a live key.

```python
sent = pushary.end_users.message("user-123", title="Refund sent", body="Your refund of 40 EUR went out today.", idempotency_key="refund-8812")
# {"messageId": ..., "externalId": ..., "createdAt": ..., "idempotent": False, "pushedDevices": 1, "metered": True}
```

The title can be up to 120 characters and the body up to 1,000. Each end user receives at most 20 an hour, counted together with lead alerts and creatives. Each message counts as one decision request. A retry with the same `idempotency_key` and content returns the first message with `idempotent` True and is not counted again. It is pushed again only if no device received the first push (`pushedDevices` 0). The message stays in the end user's inbox until your plan's retention ends.

### Rules for your end users' actions

Rules let policy answer `authorize` without asking a person. Use your full-access
key. Requires the Partner plan. Since 2.13.0.

```python
rule = pushary.authorization_rules.create(
    "refund.create",
    "allow",
    [{"parameter": "amount", "operator": "lt", "value": 50}],
)

pushary.authorization_rules.list()
pushary.authorization_rules.update(rule["id"], enabled=False)
pushary.authorization_rules.delete(rule["id"])

check = pushary.evaluate_authorization(
    "refund.create", parameters={"amount": 20}, dry_run=True
)
# {"verdict": "allow", "policy": "refund.create", "authorizationId": None, "dryRun": True}
```

A rule that asks a person can also set `expires_in_seconds`, how long they have to
answer, and `call_after_seconds`, when to phone them (2.14.0 or later). When time
runs out, the action is not approved.

It can also set `fallback_team` and `fallback_after_seconds` (2.16.0 or later): if
the end user has not answered by then, those workspace members get the question too.

Set `require_device_unlock=True` on the rule, or on one `decisions.create`, to ask
for Face ID, a fingerprint or the passcode in the Pushary app before a yes counts
(2.21.0 or later). The end user needs the Pushary phone app 1.0.99 or later. A no
works from anywhere.

Pass `external_id` on create to make a rule for one enrolled end user (2.15.0 or
later). When one of their rules names an action, only their rules decide it for
them; otherwise your workspace rules do. `list(external_id=...)` returns only that
person's rules. Each end user can have 50 rules.

A dry run records nothing. See [Rules for your end users' actions](https://pushary.com/docs/agents/rules).

## Webhooks

When the end-user answers, Pushary POSTs the result to your `callback_url`. The
request carries a `Pushary-Signature` header, an HMAC-SHA256 hex digest of a
timestamp and the raw request body signed with your webhook secret. Verify it
against the raw bytes you received with `verify_timestamped_webhook_signature`, before parsing the JSON, so a change to spacing or key order
cannot slip past the check.

Fetch or rotate the secret from the SDK:

```python
secret = pushary.decisions.get_webhook_secret()["webhookSecret"]
rotated = pushary.decisions.rotate_webhook_secret()["webhookSecret"]
```

Each callback carries two signature headers made with that secret.
`Pushary-Signature` is `t=<unix seconds>,v1=<hex HMAC-SHA256 of "<t>.<raw body>">`.
Since 2.8.0, pass it to `verify_timestamped_webhook_signature`. It refuses the
header once the timestamp is more than 300 seconds from now (`tolerance_seconds`
changes that) and refuses any value without a timestamp, so a captured callback
cannot be replayed later. `X-Pushary-Signature`, the HMAC of the body alone, is
still sent, and `verify_webhook_signature` still accepts it as before, but it gives
no replay protection: anyone who captures one callback can resend it later.
`verify_webhook_signature` also accepts that body-only value when it is placed in
`Pushary-Signature`, so use `verify_timestamped_webhook_signature`.

A Flask handler that verifies the signature and resumes your work:

```python
import os
from flask import Flask, request, abort
from pushary import TIMESTAMPED_SIGNATURE_HEADER, verify_timestamped_webhook_signature, parse_decision_callback

app = Flask(__name__)
WEBHOOK_SECRET = os.environ["PUSHARY_WEBHOOK_SECRET"]

@app.post("/webhooks/pushary")
def pushary_webhook():
    signature = request.headers.get(TIMESTAMPED_SIGNATURE_HEADER)
    if not verify_timestamped_webhook_signature(request.data, signature, WEBHOOK_SECRET):
        abort(401)

    payload = parse_decision_callback(request.data)
    if payload is None:
        abort(400)
    decision_id = payload["correlationId"]
    answer = payload.get("value")
    answered_by = payload.get("answeredBy")  # end user, fallback person or your own user, when sent
    # Resume your work now that the human has answered.
    return "", 204
```

Set an events URL in **Agent settings > Webhooks** to learn when an end user
disconnects. Verify its `Pushary-Signature` with
`verify_timestamped_webhook_signature` and the same secret, then call
`parse_enrollment_event(request.data)`. It returns `event`, `eventId`,
`externalId`, `channel` and `occurredAt`, or `None` for any other body. Retries
repeat the same `eventId`.

To also learn when an end user's phone or Mac connects, turn on **Also send
connect events** under the URL, then call `parse_connection_event(request.data)`
(2.11.0 or later). It returns both kinds, with `event` set to
`enrollment.connected` or `enrollment.disconnected`. `parse_enrollment_event`
keeps returning only disconnects.

To learn when a question runs out of time with no answer, turn on **Also send an
event when a question expires** under the URL, then call
`parse_decision_expired_event(request.data)` (2.21.0 or later). An expired question is never an
approval.

To show approvals in your own app, turn on **Also send events when a question opens and
closes** under the URL, then call `parse_decision_lifecycle_event(request.data)` (2.24.0 or
later). It returns `decision.requested` when a question starts waiting and `decision.closed`
when it is answered, cancelled or expires. Neither holds the question or the answer, so read
the decision before you act.

`request.data` is the raw request body Flask captured, which is exactly what the
signature was computed over. Do not re-serialize the parsed JSON before
verifying.

## Errors

Every method returns the parsed JSON body as a `dict`. A non-2xx response raises
`PusharyError`, which carries the HTTP `status` and the reason the server
reported.

```python
from pushary import PusharyError

try:
    pushary.decisions.get("does-not-exist")
except PusharyError as error:
    print(error.status, error.message)
```

## Security

- Keep your API key and webhook secret in environment variables.
- Rotate the webhook secret from the dashboard or via
  `rotate_webhook_secret()` if it is ever exposed.
- API keys are site-scoped, so a key can only reach its own decisions.

## License

MIT. See `LICENSE`.

## Retries and timeouts

Pass an `idempotency_key` tied to your run and step when retrying one operation. Without it, each blocking ask creates a fresh decision. Shared adapter durable creates require an explicit key and fail before sending if it is absent.

The local wait budget starts before creation; each HTTP operation receives the remaining timeout. Python uses urllib socket timeouts, which bound blocking I/O rather than guaranteeing an exact wall-clock deadline during a continuously streaming response. A creation timeout raises; retry using the same key to recover. A polling timeout returns the known pending decision for later retrieval. While polling, a network failure, 429 or 5xx is retried until the deadline, honouring `Retry-After`. Any other API error raises a `PusharyError` whose `decision_id` names the decision that is still open. Zero retains create-only behavior.

For select/input decisions, `approved` means answered, not permission for an action. Use a confirm question for approval gates and inspect actual values for other question types.

### Upgrading to 2.0

Upgrade `pushary-langgraph`, `pushary-openai-agents` or `pushary-crewai` to 0.3 alongside this SDK. Durable helpers require an explicit `idempotency_key` tied to the run and step; independent blocking calls no longer deduplicate by question text. Published LangGraph 0.2.0, CrewAI 0.2.0 and OpenAI Agents 0.2.1 declare `pushary>=1.4.0` without an upper bound. An old adapter pin can therefore install core 2.0; LangGraph 0.2.0 cannot provide the required durable key and will fail closed. Upgrade the adapter and core together. Temporarily pinning `pushary<2` preserves the old behavior, including its approval-identity defect; it is not a fix.

### Upgrading to 2.1

Shared approval gates now bind decision identity to the customer, session, tool call, full JSON input, question, target, actor, environment, parameters, and presentation. Exact retries keep their key regardless of object property order. Changed arguments or recipients create a new review. A tool call ID is required; a session ID may be empty when the framework supplies globally unique call IDs. Non-JSON inputs, non-string object keys, cycles, and non-finite numbers raise before policy evaluation or decision creation. Framework adapters must supply raw `ApprovalAsk.input`, not only a shortened question or derived parameters.

These keys intentionally differ from 2.0. Do not replay completed operations during upgrade or silently migrate an old approval onto a new key. Drain pending runs on their original version, or explicitly request fresh review while preserving your application's operation idempotency. `policy=False` now records the full subject and presentation on the human decision; a failed legacy policy endpoint retains the prior minimal fallback for compatibility.

`decisions.create` and `decisions.ask` accept `presentation`, using the existing server-validated shape with `label`, `effect`, optional `risk`, and `changes` that reference keys in `parameters`. Shared `ask_human` and `create_durable_decision` helpers forward that field plus `approval_url`, target, actor, environment, parameters, placeholder, expiry, reachability, and callback settings. Parameter values remain the source of truth for display; presentation changes name a parameter rather than carrying a second copy of its value.

### Upgrading to 2.2

`ApprovalAsk` accepts `context`. The shared approval gate sends it with the decision, so the approver can read what the notification cannot fit, such as a tool's full arguments. Context is part of the approval identity when set. An ask without context keeps the key it had in 2.1, so pending approvals carry over.

## Personal reminders

On an active Agent workspace, `client.reminders.schedule("Check the deploy", in_minutes=30)` saves a one-time reminder that survives the agent exiting. Use `at` with an explicit UTC offset for calendar times, up to 30 days away. `client.reminders.list()` lists your pending reminders; `client.reminders.cancel(reminder_id)` cancels one before dispatch starts. Confirm the returned `reminder.fireAt`. Delivery requires a connected phone and can be about a minute late. These personal reminders do not schedule agent work or Partner customer campaigns.

Personal reminder bodies must fit 180 UTF-16 units after secret redaction (most emoji use two); titles must fit 100. Oversized text is rejected. Listing and cancelling accepted reminders remain available when billing access closes.

## Links

- [Human in the loop for AI agents](https://pushary.com/human-in-the-loop?utm_source=github&utm_medium=oss-adapter&utm_campaign=pushary-python&utm_content=readme), with one page per framework.
- [Builder quickstart](https://pushary.com/docs/agents/build/quickstart?utm_source=github&utm_medium=oss-adapter&utm_campaign=pushary-python&utm_content=readme), with Python and TypeScript, and the full [Partner guide](https://pushary.com/docs/agents/embed?utm_source=github&utm_medium=oss-adapter&utm_campaign=pushary-python&utm_content=readme).
- [Partner plan](https://pushary.com/partners?utm_source=github&utm_medium=oss-adapter&utm_campaign=pushary-python&utm_content=readme), from $99 a month.
- [Browser demo](https://pushary.com/try?utm_source=github&utm_medium=oss-adapter&utm_campaign=pushary-python&utm_content=readme) of one approval.
- Built on this SDK: the [LangGraph](https://github.com/Pushary/pushary-langgraph), [CrewAI](https://github.com/Pushary/pushary-crewai), [Haystack](https://github.com/Pushary/pushary-haystack), [Strands Agents](https://github.com/Pushary/pushary-strands), [Google ADK](https://github.com/Pushary/pushary-google-adk), [Temporal](https://github.com/Pushary/pushary-temporal/tree/main/python) and [Microsoft Agent Framework](https://github.com/Pushary/pushary-agent-framework) adapters. The TypeScript version is [`@pushary/server`](https://github.com/Pushary/pushary-server).
