# postilon

Python client for the [Postilon](https://postilon.com) transactional email API. Typed, no dependencies, Python 3.9 or later.

Full API documentation: [postilon.com/docs](https://postilon.com/docs).

## Install

```bash
pip install postilon
```

## Send an email

Create an API key in the dashboard under **API Keys**, and keep it in an environment variable.

```python
import os
from postilon import Postilon

postilon = Postilon(os.environ["POSTILON_API_KEY"])

email = postilon.emails.send({
    "from": "Acme <hello@acme.com>",
    "to": "jane@example.com",
    "subject": "Your sign-in code",
    "html": "<p>Your code is <strong>482913</strong>.</p>",
    "text": "Your code is 482913.",
})
# {"id": "msg_…", "status": "queued", …}
```

Requests are plain dicts with the API's own field names (`from` is a Python keyword, so there are no keyword arguments for them), and every method returns the parsed JSON response as a dict. `send` takes every field of [`POST /v1/emails`](https://postilon.com/docs/sending): `cc`, `bcc`, `reply_to` (one address or a list), `headers`, `tags`, `attachments` (Base64 `content`, or a `file_id` from `postilon.files.upload`), `template_id` with `variables` (strings or numbers) or, as in Resend, `"template": {"id": ..., "variables": {...}}`, `scheduled_at` and `stream`. `postilon.types` has `TypedDict` definitions for type checkers.

The client also covers `emails.send_batch`, `get`, `list`, `update` (reschedule), `cancel`, `resend` ([send an email again](https://postilon.com/docs/sending#send-an-email-again)), `check`, `validate` and `validate_batch` (whether addresses can receive mail; 40 credits each), `share` (a link that shows the email for 48 hours) and `export_csv`; `domains` (`create` takes Resend's `custom_return_path`, the return path's subdomain; `get_connect_link` and `get_zone_file` add the records at the DNS provider; `get_dmarc_report` tells who sends in the domain's name; with a custom tracking subdomain: `get_tracking`, `set_tracking`, `verify_tracking`, `delete_tracking`), `templates`, `files`, `suppressions` (with `import_csv` and `export_csv` for [a list as CSV](https://postilon.com/docs/suppressions#import-and-export-a-list)), `webhooks` (with `replay_failed` after an outage and `rotate_secret` to [change the signing secret](https://postilon.com/docs/webhooks#change-the-secret)), `inbound`, `forwarding_rules` ([forwarding](https://postilon.com/docs/inbound#forwarding)), `streams` and `analytics`; [inboxes](#inboxes); and marketing email: `contacts`, `contact_properties`, `segments`, `topics`, `forms` ([signup forms](https://postilon.com/docs/forms)), `broadcasts`, `automations`, `events` and `marketing` (usage and settings); and [API keys and credits](#api-keys-and-credits), with `workspaces.usage`. `Postilon(key, base_url=…, timeout=30.0)` changes the API address or the timeout in seconds.

## Batch

`emails.send_batch` sends up to 1,000 emails, by default all or nothing. As in Resend, give a list of emails, each with every field of `send` except `attachments`:

```python
result = postilon.emails.send_batch([
    {"from": "Acme <hello@acme.com>", "to": "jane@example.com", "subject": "Your receipt", "html": "<p>Thanks.</p>"},
    {"from": "Acme <news@acme.com>", "to": "omar@example.com", "template_id": "tmpl_1", "variables": {"name": "Omar"}, "scheduled_at": "tomorrow at 9am"},
])
# result["data"] has an "id" per email, in order
```

A dict with shared content and a `batch` of recipients works too: `send_batch({"from": …, "subject": …, "html": …, "batch": [{"to": …, "variables": …, "scheduled_at": …}]})`.

With `batch_validation="permissive"`, as in Resend, an email that fails a check is left out and the others are sent. `errors` says which (`index`, from 0) and why, and `data` holds only the accepted ones:

```python
result = postilon.emails.send_batch(emails, batch_validation="permissive", idempotency_key="digest-2026-12-22")
for error in result["errors"]:
    print(emails[error["index"]]["to"], error["message"])
```

## Scheduling and templates

With `scheduled_at`, an RFC 3339 time or a phrase such as `"in 1 hour"` or `"tomorrow at 9am"` (as in Resend; also per email in `send_batch`), the email waits as `scheduled`, at most 30 days ahead. Until it goes out, `emails.update` moves it to another time in the future and at most 30 days ahead (`400 invalid_scheduled_at` otherwise; `409 cannot_reschedule` once it is no longer scheduled), and `emails.cancel` cancels it:

```python
postilon.emails.update(email["id"], {"scheduled_at": "2026-11-02T09:00:00Z"})
```

Editing a [template](https://postilon.com/docs/sending#templates) changes its draft; emails are sent with the version last published. `status` is `draft` until the first `publish`, then `published`, and `has_unpublished_versions` says whether the draft differs from what is sent:

```python
template = postilon.templates.create({
    "name": "Order shipped",
    "subject_template": "Order {{ order_id }} is on its way",
    "html_template": "<p>Hi {{ name }}, your {{ total }} items have shipped.</p>",
    "variables": [
        {"key": "name", "type": "string", "fallback_value": "there"},
        {"key": "order_id", "type": "string", "fallback_value": None},
        {"key": "total", "type": "number", "fallback_value": None},
    ],
})
postilon.templates.publish(template["id"])

postilon.emails.send({"from": "shop@acme.com", "to": "jane@example.com", "template_id": template["id"], "variables": {"order_id": "A-1001", "total": 3}})
```

A declared variable without a fallback must be sent (`422 missing_template_variable`), and a `number` variable takes a number (`422 invalid_template_variable`). Sending with a template never published fails with `422 template_not_published`. A template's `translations` hold its content in other languages, and `language` in `send` (such as `id` or `pt-BR`) chooses one. Templates can share a header and footer: create a [layout](https://postilon.com/docs/sending#layouts) with `"type": "layout"` and `{{ @content }}` in its HTML, and give its ID as their `layout_id`. `templates` also has `list`, `get`, `update` (the draft), `duplicate` (a new draft named "… (copy)") and `delete`. A template's optional `alias` (such as `reset-password`, set in `create` or `update`; `None` removes it) works wherever its ID does: in `template_id`, `template["id"]` and every `templates` method.

## Streams

Streams keep kinds of email apart, such as receipts and a newsletter, each with its own suppressions. Every workspace has the `transactional` stream, which cannot be changed or deleted. A stream name is 1 to 32 lowercase letters, digits or hyphens:

```python
postilon.streams.create({"name": "receipts", "description": "Order receipts"})

postilon.emails.send({"from": "billing@acme.com", "to": "jane@example.com", "subject": "Receipt", "text": "Thanks.", "stream": "receipts"})
postilon.emails.list(stream="receipts")
postilon.suppressions.create({"email_address": "jane@example.com", "reason": "unsubscribe", "stream": "receipts"})
```

Without `stream`, an email goes in the API key's stream, or else in `transactional`; `send_batch` with shared content takes one `stream` for the whole batch. A key bound to a stream can send only in it (`403 stream_restricted`). A suppression without `stream` applies to every stream. Emails and email webhook events carry their `stream`. `streams` also has `list()`, `get(name)`, `update(name, {"description": …})` and `delete(name)`, which fails with `409 stream_in_use` while an active API key sends in the stream.

## Test keys

`ps_test_…` keys are for development: emails are accepted, rendered and reported like real ones, but nothing is delivered and nothing counts toward your plan, and any `from` address works. `ps_live_…` keys send real mail from a [verified domain](https://postilon.com/docs/domains). The SDK treats both the same.

## Idempotency

Pass an idempotency key, such as the order or event ID the email is for, so a retried request never sends twice. It is sent as the `Idempotency-Key` header:

```python
postilon.emails.send(
    {"from": "billing@acme.com", "to": "jane@example.com", "subject": "Receipt for order #123", "text": "Thanks."},
    idempotency_key="receipt-order-123",
)
```

A retry with the same key and body returns the original response. The same key with a different body fails with `409 idempotency_key_reused`, so use one key per email.

## Errors

When the API answers with an error, the call raises `PostilonError` with the HTTP `status`, the `code` and the `message` ([list of codes](https://postilon.com/docs/errors)). Network failures raise the `urllib.error.URLError` that `urllib` raised.

```python
from postilon import PostilonError

try:
    postilon.emails.send({"from": "hello@acme.com", "to": "jane@example.com", "subject": "Hi", "text": "Hi"})
except PostilonError as err:
    if err.code == "rate_limit_exceeded":
        ...  # err.rate_limit_reset: when the window resets, in Unix seconds (X-RateLimit-Reset)
    else:
        print(err.status, err.code, err.message)  # 403 domain_not_verified …
```

A workspace can make 100 requests per second; use `emails.send_batch` for many emails at once. `429 daily_limit_reached` means the daily sending limit is reached, and retrying within the second will not help. Streams add `403 stream_restricted`, `409 stream_exists` and `409 stream_in_use`. An error response that is not JSON (from a proxy, say) gets the code `http_error`.

## Pagination

Lists return `{"object": "list", "data", "count", "total", "has_more"}` and take `limit` (default 100, at most 1000) and `offset`, newest first:

```python
offset = 0
while True:
    page = postilon.emails.list(status="bounced", limit=100, offset=offset)
    for email in page["data"]:
        print(email["id"], email["to"])
    if not page["has_more"]:
        break
    offset += page["count"]
```

To copy the events of all emails into a warehouse, go on from the last cursor on each run ([guide](https://postilon.com/docs/log-tools#a-warehouse)):

```python
after = load_cursor()  # None the first time
while True:
    page = postilon.emails.list_events(after=after, limit=1000)
    store(page["data"])
    after = page["next_cursor"]
    save_cursor(after)
    if not page["has_more"]:
        break
```

## Verify webhooks

Each webhook request carries `X-Postilon-Signature: t=<unix>,v1=<hex>`. Verify it against the **raw** body, before any JSON parsing, with the endpoint's signing secret (`whsec_…`, returned when the endpoint is created). Signatures older than 5 minutes are refused; change that with `tolerance_seconds=`.

```python
import json
import os
from flask import Flask, request
from postilon import verify_webhook_signature

app = Flask(__name__)

@app.post("/webhooks/postilon")
def postilon_webhook():
    body = request.get_data()  # the raw bytes
    if not verify_webhook_signature(body, request.headers.get("X-Postilon-Signature"), os.environ["POSTILON_WEBHOOK_SECRET"]):
        return "", 400
    event = json.loads(body)
    if event["type"] == "email.bounced":
        ...  # event["data"]["recipient"] bounced
    return "", 200
```

Besides the email events, webhooks can subscribe to [inbox events](https://postilon.com/docs/webhooks#inbox-events): `inbox.created`, `inbox.updated`, `inbox.deleted`, `inbox.thread.created`, `inbox.email.received`, `inbox.email.sent`, `inbox.thread.folder.updated`, `inbox.thread.read.updated`, `inbox.thread.labels.updated`, `inbox.thread.assigned`, `inbox.thread.unassigned` and the drafts' `inbox.draft.created`, `inbox.draft.updated`, `inbox.draft.deleted` and `inbox.draft.sent`. Their `data` is typed as `postilon.types.InboxEventData`, such as `thread` and `email` (the message without its `html` and `text`) for `inbox.email.received`; `"subscribed_events": ["*"]` gets every type, including those added later.

`postilon.webhooks.verify_signature(...)` is the same function. Answer with a `2xx` within 8 seconds and do slow work afterwards. Events can arrive more than once and out of order, so use the event `id` to ignore duplicates. See [Webhooks](https://postilon.com/docs/webhooks).

## Receive email

Turn on inbound for a verified domain (or a subdomain of it), and add the MX record it returns:

```python
domain = postilon.domains.update("dom_…", {"inbound_domain": "reply.acme.com"})
# domain["inbound_record"]: {"type": "MX", "name": "reply.acme.com", "value": "inbound-smtp.us-east-1.amazonaws.com", "priority": 10, …}
```

Each message then reaches your webhooks as `email.received`, with its text and HTML (up to 256 KB), attachment list, SPF, DKIM and DMARC results and a `spam` flag. Read received email with `postilon.inbound.list`, `get`, `attachment(id, index)` and `raw(id)`; the last two return `bytes` (`email.message_from_bytes` parses the raw message). See [Inbound email](https://postilon.com/docs/inbound).

## Contacts and broadcasts

Broadcasts go to a [segment](https://postilon.com/docs/audience) of your contacts. A contact is named by its ID or its email address:

```python
segment = postilon.segments.create({"name": "Customers"})
postilon.contacts.create({"email": "jane@example.com", "first_name": "Jane", "segments": [{"id": segment["id"]}]})
postilon.contacts.update("jane@example.com", {"properties": {"plan": "pro"}})

broadcast = postilon.broadcasts.create({
    "name": "December news",
    "from": "Acme <news@acme.com>",
    "subject": "What is new",
    "segment_id": segment["id"],
    "html": '<p>Hi {{ contact.first_name | "there" }}</p><p><a href="{{ unsubscribe_url }}">Unsubscribe</a></p>',
})
postilon.broadcasts.test(broadcast["id"], ["you@acme.com"])
postilon.broadcasts.send(broadcast["id"], scheduled_at="2026-12-24T09:00:00+07:00")  # or now, without scheduled_at
```

A segment with `conditions` is [dynamic](https://postilon.com/docs/audience#dynamic-segments): it holds the contacts that meet them, kept up to date as contacts change.

```python
conditions = {"type": "rule", "field": "contact.properties.plan", "operator": "eq", "value": "pro"}
postilon.segments.preview(conditions)["contact_count"]  # how many match now
postilon.segments.create({"name": "Pro customers", "conditions": conditions})
```

`broadcasts.export_recipients_csv(id)` returns every email of a broadcast as CSV text, with when it was delivered, opened and clicked. `contacts.import_csv(data, column_map=…, on_conflict="skip")` imports a CSV (bytes or str). A scheduled broadcast that the plan no longer allows when its time comes goes back to draft with `status_reason`. See [Broadcasts](https://postilon.com/docs/broadcasts).

## Template editor in your product

On a Scale plan, let one of your own customers edit a template inside your product. Make a session on your server and show its `url` in an iframe ([guide](https://postilon.com/docs/embedded-editor)):

```python
session = postilon.templates.create_editor_session("tmpl_…", {
    "origins": ["https://app.acme.com"],
    "customer": "shop_1",
})
```

## Automations and events

Send a custom event when something happens in your app; every active [automation](https://postilon.com/docs/automations) on it starts a run for the contact. An idempotency key built from your own record makes a retry start nothing more for 24 hours:

```python
postilon.events.send(
    {"event": "user.created", "email": "steve@example.com", "payload": {"plan": "pro"}},
    idempotency_key="signup-usr_123",
)
# {"object": "event", "event": "user.created", "runs_started": 1}
```

Name the contact with `email` or `contact_id`, not both. `automations` has `create`, `activate`, `pause`, `test_step`, `list_runs(id, status=["running", "failed"])`, `get_run`, `cancel_run` and `retry_run`.

A condition can split the run into [branches](https://postilon.com/docs/automations#branches), and `test_step` sends one email step, in any branch, as a test:

```python
automation = postilon.automations.create({
    "name": "Welcome series",
    "trigger": {"type": "event", "event_name": "user.created"},
    "steps": [{
        "key": "is_pro",
        "type": "condition",
        "config": {"type": "rule", "field": "event.plan", "operator": "eq", "value": "pro"},
        "branches": {
            "condition_met": [{"key": "pro_welcome", "type": "send_email", "config": {"from": "Acme <hello@news.acme.com>", "subject": "Welcome to Pro", "html": "<p>…</p>"}}],
            "condition_not_met": [
                {"key": "wait", "type": "delay", "config": {"duration": "3 days"}},
                {"key": "upgrade", "type": "send_email", "config": {"from": "Acme <hello@news.acme.com>", "subject": "Three things Pro does", "html": "<p>…</p>"}},
            ],
        },
    }],
})
postilon.automations.test_step(automation["id"], "upgrade", ["you@acme.com"], payload={"plan": "free"})
# {"sent": 1, "email_ids": ["…"]}
```

A run's `steps` give the `branch` each condition with branches took.

Two steps [change the contact](https://postilon.com/docs/automations#add-to-segment-and-update-contact) instead of sending email: `add_to_segment` adds it to a segment, and `contact_update` changes it as `contacts.update` does (`properties` are merged, and `None` removes one):

```python
"steps": [
    {"key": "join_customers", "type": "add_to_segment", "config": {"segment_id": "seg_…"}},
    {"key": "mark_onboarded", "type": "contact_update", "config": {"properties": {"plan": "pro", "trial_ends": None}}},
]
```

In a run, such a step has the `segment_id` it added the contact to, or the `changes` it made, such as `{"properties": {"plan": "pro"}}`. One that changes nothing completes with the `reason` `already_in_segment` or `no_change`; one whose segment or property was deleted fails the run (`segment_not_found`, `property_not_found`, `property_type_mismatch`).

Any `contact_update` value can be a [variable](https://postilon.com/docs/automations#add-to-segment-and-update-contact) read when the step runs, such as `{"var": "event.plan"}` or `{"var": "contact.first_name"}`. Three more steps send no email: [`topic_update`](https://postilon.com/docs/automations#update-topic-subscription) opts the contact in to or out of a topic, [`skip_repeats`](https://postilon.com/docs/automations#skip-repeats) ends the run (`skipped`, `skip_repeats`) when the contact already went through it, and [`contact_delete`](https://postilon.com/docs/automations#delete-contact) deletes the contact and ends the run. A [`wait_for_event`](https://postilon.com/docs/automations#wait-for-an-event) step waits until the contact receives the event, or until `timeout`; the run keeps the payload in `wait_events`, which a condition after it reads:

```python
"steps": [
    {"key": "once", "type": "skip_repeats", "config": {"skip": "for", "duration": "7 days"}},
    {"key": "save_plan", "type": "contact_update", "config": {"properties": {"plan": {"var": "event.plan"}}}},
    {"key": "stop_tips", "type": "topic_update", "config": {"topic_id": "top_…", "subscription": "opt_out"}},
    {"key": "wait_payment", "type": "wait_for_event", "config": {"event_name": "payment.succeeded", "timeout": "3 days"}},
    {"key": "paid", "type": "condition",
     "config": {"type": "rule", "field": "wait_events.payment.succeeded", "operator": "exists"},
     "branches": {"condition_met": [...], "condition_not_met": [...]}},
]
```

While it waits, the run's step has the `status` `waiting`, the `event_name` and the time it waits `until`; afterwards the `reason` `received` or `timed_out`. `retry_run` retries a `failed` run as a new run (once, within 30 days, if it sent no email) or a `quota_exceeded` run at once, and returns the run that goes on; the new run has `retry_of`, the failed one `retried_run_id`. It can send real email:

```python
run = postilon.automations.retry_run("aut_…", "run_…")
```

[Exit events](https://postilon.com/docs/automations#exit-events) end a contact's run early, wherever it is, with the status `exited`:

```python
postilon.automations.update("aut_…", {"exit_events": [{"event_name": "order.paid"}]})
```

## Inboxes

An [inbox](https://postilon.com/docs/inboxes) keeps the mail to an address on an inbound domain in threads. An inbox is named by its ID or its address:

```python
postilon.inboxes.create({"email_address": "support@reply.acme.com", "name": "Support", "from_name": "Acme Support"})

threads = postilon.inboxes.list_threads("support@reply.acme.com", folders=["inbox"], read=False)
for thread in threads["data"]:
    messages = postilon.inboxes.list_thread_emails("support@reply.acme.com", thread["id"])
    last = messages["data"][-1]
    postilon.inboxes.reply("support@reply.acme.com", thread["id"], last["id"], {"text": "Thanks, we are on it."}, idempotency_key=f"ack-{last['id']}")
    postilon.inboxes.update_thread("support@reply.acme.com", thread["id"], {"folder": "archive"})
```

`inboxes.send(inbox, {"to", "subject", "html" or "text"})` starts a new thread, `forward` sends a message on with its attachments, and `create_draft` saves a reply or a new email that your team can change before `send_draft` (also `list_drafts`, `get_draft`, `update_draft`, `delete_draft`, and `add_draft_attachment(inbox, draft_id, "a.pdf", data)`). `update_thread` with `assignee_email` assigns a thread to a member. Sending from an inbox needs a live key and uses one credit per recipient. Threads also have `search_threads`, labels (`create_label`, `add_thread_labels`, `set_thread_labels`, `remove_thread_label`) and `delete_thread`, which moves a thread to the trash.

## API keys and credits

The `token` of a new API key is returned only once, so store it right away:

```python
created = postilon.api_keys.create({"name": "Billing service", "scope": "sending_access", "stream": "receipts"})
token = created["token"]  # ps_live_…

sent = postilon.emails.list(api_key_id=created["api_key"]["id"])  # emails this key sent
postilon.api_keys.pause(created["api_key"]["id"])  # stops it until resume()
postilon.api_keys.revoke(created["api_key"]["id"])  # stops it for good
```

`create` also takes `environment` (`live` or `test`), `expires_in_days` and `domain_id`, which lets the key send only from that domain. With the scope `custom`, `permissions` such as `{"emails": "write", "domains": "read"}` open only those [parts of the API](https://postilon.com/docs/api#key-permissions). A key cannot create one that may do more than itself (`403 insufficient_scope`).

`postilon.credits.get()` returns the `plan` with its `emails` and `used` this month, the `credit_balance` for emails beyond it, the `next_expiry` and `live_sent_24h`; `credits.list_ledger(limit=…, offset=…)` lists every change of the balance, newest first. Plans and credits are bought in the dashboard. `postilon.workspaces.usage()` returns the domains and members against the workspace's limits, and `emails.export_csv()` every email of the workspace as CSV text.

## License

MIT, see [LICENSE](./LICENSE).
