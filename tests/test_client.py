import email
import email.policy
import json
import threading
import unittest
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, List, Optional, Tuple, cast
from urllib.parse import parse_qsl, urlsplit

from postilon import Postilon, PostilonError
from postilon.types import AutomationRun, AutomationStep, CreateWebhookParams, InboxEventData, WebhookEvent

KEY = "ps_test_abc123"

# (status, headers, body) answered for a recorded request.
Response = Tuple[int, Dict[str, str], bytes]


def json_response(status: int, body: Any, headers: Optional[Dict[str, str]] = None) -> Response:
    return status, {"Content-Type": "application/json", **(headers or {})}, json.dumps(body).encode()


class FakeAPI:
    """A local HTTP server that records each request and answers with ``respond(call)``."""

    def __init__(self) -> None:
        self.calls: List[Dict[str, Any]] = []
        self.respond: Callable[[Dict[str, Any]], Response] = lambda call: json_response(200, {"ok": True})
        api = self

        class Handler(BaseHTTPRequestHandler):
            def _handle(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else None
                parts = urlsplit(self.path)
                call = {
                    "method": self.command,
                    "path": parts.path,
                    "raw_path": self.path,
                    "query": dict(parse_qsl(parts.query)),
                    "headers": {k.lower(): v for k, v in self.headers.items()},
                    "body": json.loads(raw) if raw and self.headers.get("Content-Type") == "application/json" else raw,
                }
                api.calls.append(call)
                status, headers, body = api.respond(call)
                self.send_response(status)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _handle

            def log_message(self, *args: Any) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


class ClientTest(unittest.TestCase):
    def setUp(self) -> None:
        self.api = FakeAPI()
        self.addCleanup(self.api.close)
        self.client = Postilon(KEY, base_url=self.api.url + "/")

    def test_send_with_auth_json_body_and_idempotency_key(self) -> None:
        accepted = {"id": "msg_1", "status": "queued", "from": "hello@acme.com", "to": ["jane@example.com"]}
        self.api.respond = lambda call: json_response(202, accepted)
        params = {
            "from": "Acme <hello@acme.com>",
            "to": ["jane@example.com"],
            "subject": "Receipt",
            "html": "<p>Grüße 🎉</p>",
            "attachments": [{"filename": "a.pdf", "content_type": "application/pdf", "content": "JVBERi0="}, {"file_id": "file_1"}],
            "variables": {"name": "Jane"},
            "stream": "receipts",
        }
        res = self.client.emails.send(params, idempotency_key="receipt-order-123")  # type: ignore[arg-type]
        self.assertEqual(res, accepted)
        [call] = self.api.calls
        self.assertEqual((call["method"], call["path"]), ("POST", "/v1/emails"))
        self.assertEqual(call["headers"]["authorization"], f"Bearer {KEY}")
        self.assertEqual(call["headers"]["content-type"], "application/json")
        self.assertEqual(call["headers"]["idempotency-key"], "receipt-order-123")
        self.assertEqual(call["headers"]["user-agent"], "postilon-python/1.27.0")
        self.assertEqual(call["body"], params)

    def test_batch_validation_and_idempotency_key(self) -> None:
        emails = [{"from": "a@acme.com", "to": "b", "subject": "s", "text": "t"}]
        self.client.emails.send_batch(emails, idempotency_key="batch-1", batch_validation="permissive")  # type: ignore[arg-type]
        self.client.emails.send_batch(emails)  # type: ignore[arg-type]
        first, second = (call["headers"] for call in self.api.calls)
        self.assertEqual((first["x-batch-validation"], first["idempotency-key"]), ("permissive", "batch-1"))
        self.assertNotIn("x-batch-validation", second)

    def test_no_idempotency_key_unless_given(self) -> None:
        self.client.emails.send({"from": "a@acme.com", "to": "b@example.com", "subject": "s", "text": "t"})
        self.assertNotIn("idempotency-key", self.api.calls[0]["headers"])

    def test_get_sends_no_body_and_builds_list_queries(self) -> None:
        self.client.emails.list(status="bounced", q="jane", source="api", stream="receipts", api_key_id="key_1", days=7, limit=50, offset=100)
        [call] = self.api.calls
        self.assertEqual((call["method"], call["path"], call["body"]), ("GET", "/v1/emails", None))
        self.assertNotIn("content-type", call["headers"])
        self.assertEqual(call["query"], {"status": "bounced", "q": "jane", "source": "api", "stream": "receipts", "api_key_id": "key_1", "days": "7", "limit": "50", "offset": "100"})

    def test_zone_file_as_text(self) -> None:
        zone = "bounces.acme.com. 3600 IN CNAME feedback.postilon.com.\n"
        self.api.respond = lambda call: (200, {"Content-Type": "text/plain"}, zone.encode("utf-8"))
        self.assertEqual(self.client.domains.get_zone_file("dom_1"), zone)
        [call] = self.api.calls
        self.assertEqual((call["method"], call["raw_path"]), ("GET", "/v1/domains/dom_1/zone-file"))

    def test_export_csv_as_text(self) -> None:
        csv = "id,from,to,subject,status,stream,transport,dkim_signed,credits_used,created_at\nmsg_1,a@acme.com,b@example.com,Grüße,delivered,transactional,rest_api,true,1,2026-12-20T09:00:00Z\n"
        self.api.respond = lambda call: (200, {"Content-Type": "text/csv"}, csv.encode("utf-8"))
        self.assertEqual(self.client.emails.export_csv(), csv)
        [call] = self.api.calls
        self.assertEqual((call["method"], call["raw_path"], call["body"]), ("GET", "/v1/emails/export.csv", None))

        self.client.emails.export_csv(status="bounced", tag="category:receipt", template_id="tmpl_1", recipient="jane@example.com")
        self.assertEqual(self.api.calls[1]["query"], {"status": "bounced", "tag": "category:receipt", "template_id": "tmpl_1", "recipient": "jane@example.com"})

        self.assertEqual(self.client.broadcasts.export_recipients_csv("bc_1"), csv)
        self.assertEqual(self.api.calls[2]["raw_path"], "/v1/broadcasts/bc_1/recipients/export.csv")

    def test_list_events(self) -> None:
        self.client.emails.list_events(after="cur_1", type="email.delivered,email.bounced", limit=1000)
        [call] = self.api.calls
        self.assertEqual((call["method"], call["raw_path"].split("?")[0]), ("GET", "/v1/emails/events"))
        self.assertEqual(call["query"], {"after": "cur_1", "type": "email.delivered,email.bounced", "limit": "1000"})

    def test_omits_unset_query_parameters(self) -> None:
        self.client.webhooks.list_deliveries(limit=10)
        self.assertEqual(self.api.calls[0]["raw_path"], "/v1/webhooks/deliveries?limit=10")

    def test_encodes_ids(self) -> None:
        self.client.emails.get("msg_a/b?c")
        self.assertEqual(self.api.calls[0]["raw_path"], "/v1/emails/msg_a%2Fb%3Fc")

    def test_refuses_a_missing_api_key(self) -> None:
        with self.assertRaisesRegex(ValueError, "API key is required"):
            Postilon("")

    def test_routes(self) -> None:
        c = self.client
        inbox_hook: CreateWebhookParams = {"url": "https://acme.com/hook", "subscribed_events": ["inbox.email.received", "*"]}
        routes: List[Tuple[Callable[[], Any], str, str, Any]] = [
            (lambda: c.emails.send_batch({"from": "a@acme.com", "stream": "receipts", "batch": [{"to": "b@example.com"}]}), "POST", "/v1/emails/batch", {"from": "a@acme.com", "stream": "receipts", "batch": [{"to": "b@example.com"}]}),
            (lambda: c.emails.send_batch({"from": "a@acme.com", "batch": [{"to": "b@example.com", "scheduled_at": "tomorrow at 9am"}]}), "POST", "/v1/emails/batch", {"from": "a@acme.com", "batch": [{"to": "b@example.com", "scheduled_at": "tomorrow at 9am"}]}),
            (lambda: c.emails.send_batch({"from": "a@acme.com", "template_id": "tmpl_1", "batch": [{"to": "b@example.com", "variables": {"name": "Jane", "total": 19.9, "count": 3}}]}), "POST", "/v1/emails/batch", {"from": "a@acme.com", "template_id": "tmpl_1", "batch": [{"to": "b@example.com", "variables": {"name": "Jane", "total": 19.9, "count": 3}}]}),
            (lambda: c.emails.send_batch([{"from": "a@acme.com", "to": ["b@example.com"], "cc": "c@example.com", "subject": "Receipt", "html": "<p>Hi</p>", "tags": [{"name": "kind", "value": "receipt"}]}, {"from": "news@acme.com", "to": "d@example.com", "template_id": "tmpl_1", "variables": {"name": "Dee"}, "scheduled_at": "in 1 hour"}]), "POST", "/v1/emails/batch", [{"from": "a@acme.com", "to": ["b@example.com"], "cc": "c@example.com", "subject": "Receipt", "html": "<p>Hi</p>", "tags": [{"name": "kind", "value": "receipt"}]}, {"from": "news@acme.com", "to": "d@example.com", "template_id": "tmpl_1", "variables": {"name": "Dee"}, "scheduled_at": "in 1 hour"}]),
            (lambda: c.emails.send_batch(({"from": "a@acme.com", "to": "b@example.com", "subject": "s", "text": "t"},)), "POST", "/v1/emails/batch", [{"from": "a@acme.com", "to": "b@example.com", "subject": "s", "text": "t"}]),
            (lambda: c.emails.send({"from": "a@acme.com", "to": "b@example.com", "reply_to": ["r@acme.com", "Ops <ops@acme.com>"], "template": {"id": "tmpl_1", "variables": {"name": "Bo", "total": 9}}}), "POST", "/v1/emails", {"from": "a@acme.com", "to": "b@example.com", "reply_to": ["r@acme.com", "Ops <ops@acme.com>"], "template": {"id": "tmpl_1", "variables": {"name": "Bo", "total": 9}}}),
            (lambda: c.emails.send_batch({"from": "a@acme.com", "reply_to": ["r@acme.com"], "template": {"id": "tmpl_1"}, "batch": [{"to": "b@example.com", "variables": {"name": "Bo"}}]}), "POST", "/v1/emails/batch", {"from": "a@acme.com", "reply_to": ["r@acme.com"], "template": {"id": "tmpl_1"}, "batch": [{"to": "b@example.com", "variables": {"name": "Bo"}}]}),
            (lambda: c.emails.send_batch([{"from": "a@acme.com", "to": "b@example.com", "reply_to": ["r@acme.com", "s@acme.com"], "template": {"id": "tmpl_1", "variables": {"name": "Bo"}}}]), "POST", "/v1/emails/batch", [{"from": "a@acme.com", "to": "b@example.com", "reply_to": ["r@acme.com", "s@acme.com"], "template": {"id": "tmpl_1", "variables": {"name": "Bo"}}}]),
            (lambda: c.broadcasts.update("bc_1", {"reply_to": ["r@acme.com", "s@acme.com"]}), "PATCH", "/v1/broadcasts/bc_1", {"reply_to": ["r@acme.com", "s@acme.com"]}),
            (lambda: c.emails.update("msg_1", {"scheduled_at": "2026-11-02T09:00:00Z"}), "PATCH", "/v1/emails/msg_1", {"scheduled_at": "2026-11-02T09:00:00Z"}),
            (lambda: c.emails.cancel("msg_1"), "POST", "/v1/emails/msg_1/cancel", None),
            (lambda: c.domains.create({"domain_name": "acme.com"}), "POST", "/v1/domains", {"domain_name": "acme.com"}),
            (lambda: c.domains.create({"domain_name": "acme.com", "custom_return_path": "send"}), "POST", "/v1/domains", {"domain_name": "acme.com", "custom_return_path": "send"}),
            (lambda: c.domains.list(), "GET", "/v1/domains", None),
            (lambda: c.domains.get("dom_1"), "GET", "/v1/domains/dom_1", None),
            (lambda: c.domains.verify("dom_1"), "POST", "/v1/domains/dom_1/verify", None),
            (lambda: c.domains.update("dom_1", {"inbound_domain": "reply.acme.com"}), "PATCH", "/v1/domains/dom_1", {"inbound_domain": "reply.acme.com"}),
            (lambda: c.domains.delete("dom_1"), "DELETE", "/v1/domains/dom_1", None),
            (lambda: c.emails.validate("bob@acme.com"), "POST", "/v1/emails/validate", {"email": "bob@acme.com"}),
            (lambda: c.emails.validate_batch(["bob@acme.com"]), "POST", "/v1/emails/validate/batch", {"emails": ["bob@acme.com"]}),
            (lambda: c.emails.share("msg_1"), "POST", "/v1/emails/msg_1/share", None),
            (lambda: c.emails.list(from_="2026-12-01", to="2026-12-10", tz="UTC"), "GET", "/v1/emails?from=2026-12-01&to=2026-12-10&tz=UTC", None),
            (lambda: c.domains.get_dmarc_report("dom_1", days=7), "GET", "/v1/domains/dom_1/dmarc?days=7", None),
            (lambda: c.emails.check({"from": "a@acme.com", "subject": "Hi"}), "POST", "/v1/emails/check", {"from": "a@acme.com", "subject": "Hi"}),
            (lambda: c.templates.create({"name": "Welcome"}), "POST", "/v1/templates", {"name": "Welcome"}),
            (lambda: c.templates.create({"name": "Reset", "alias": "reset-password"}), "POST", "/v1/templates", {"name": "Reset", "alias": "reset-password"}),
            (lambda: c.templates.get("reset-password"), "GET", "/v1/templates/reset-password", None),
            (lambda: c.templates.update("reset-password", {"alias": None}), "PATCH", "/v1/templates/reset-password", {"alias": None}),
            (lambda: c.templates.create({"name": "Welcome", "html_template": "<p/>", "design": {"version": 1, "blocks": []}}), "POST", "/v1/templates", {"name": "Welcome", "html_template": "<p/>", "design": {"version": 1, "blocks": []}}),
            (lambda: c.templates.update("tmpl_1", {"design": None}), "PATCH", "/v1/templates/tmpl_1", {"design": None}),
            (lambda: c.templates.update("tmpl_1", {"translations": [{"language": "id", "subject_template": "Halo"}]}), "PATCH", "/v1/templates/tmpl_1", {"translations": [{"language": "id", "subject_template": "Halo"}]}),
            (lambda: c.templates.list(limit=5), "GET", "/v1/templates?limit=5", None),
            (lambda: c.templates.get("tmpl_1"), "GET", "/v1/templates/tmpl_1", None),
            (lambda: c.templates.update("tmpl_1", {"html_template": "<p/>"}), "PATCH", "/v1/templates/tmpl_1", {"html_template": "<p/>"}),
            (lambda: c.templates.update("tmpl_1", {"variables": ["name", {"key": "total", "type": "number", "fallback_value": 0}]}), "PATCH", "/v1/templates/tmpl_1", {"variables": ["name", {"key": "total", "type": "number", "fallback_value": 0}]}),
            (lambda: c.templates.publish("tmpl_1"), "POST", "/v1/templates/tmpl_1/publish", None),
            (lambda: c.templates.duplicate("tmpl_1"), "POST", "/v1/templates/tmpl_1/duplicate", None),
            (lambda: c.templates.list_versions("tmpl_1", limit=5), "GET", "/v1/templates/tmpl_1/versions?limit=5", None),
            (lambda: c.templates.get_version("tmpl_1", 2), "GET", "/v1/templates/tmpl_1/versions/2", None),
            (lambda: c.templates.create_editor_session("tmpl_1", {"origins": ["https://a.com"]}), "POST", "/v1/templates/tmpl_1/editor-sessions", {"origins": ["https://a.com"]}),
            (lambda: c.templates.delete_editor_session("tmpl_1", "eds_1"), "DELETE", "/v1/templates/tmpl_1/editor-sessions/eds_1", None),
            (lambda: c.templates.restore_version("tmpl_1", 2), "POST", "/v1/templates/tmpl_1/versions/2/restore", None),
            (lambda: c.templates.delete("tmpl_1"), "DELETE", "/v1/templates/tmpl_1", None),
            (lambda: c.files.upload({"filename": "a.pdf", "content": "JVBERi0="}), "POST", "/v1/files", {"filename": "a.pdf", "content": "JVBERi0="}),
            (lambda: c.files.list(), "GET", "/v1/files", None),
            (lambda: c.files.delete("file_1"), "DELETE", "/v1/files/file_1", None),
            (lambda: c.suppressions.list(offset=100), "GET", "/v1/suppressions?offset=100", None),
            (lambda: c.suppressions.list(q="@acme.com", limit=10), "GET", "/v1/suppressions?q=%40acme.com&limit=10", None),
            (lambda: c.suppressions.create({"email_address": "jane@example.com"}), "POST", "/v1/suppressions", {"email_address": "jane@example.com"}),
            (lambda: c.suppressions.create({"email_address": "jane@example.com", "reason": "unsubscribe", "stream": "newsletter"}), "POST", "/v1/suppressions", {"email_address": "jane@example.com", "reason": "unsubscribe", "stream": "newsletter"}),
            (lambda: c.suppressions.delete("sup_1"), "DELETE", "/v1/suppressions/sup_1", None),
            (lambda: c.webhooks.create({"url": "https://acme.com/hook", "subscribed_events": ["email.received"]}), "POST", "/v1/webhooks", {"url": "https://acme.com/hook", "subscribed_events": ["email.received"]}),
            (lambda: c.webhooks.create(inbox_hook), "POST", "/v1/webhooks", {"url": "https://acme.com/hook", "subscribed_events": ["inbox.email.received", "*"]}),
            (lambda: c.webhooks.list(), "GET", "/v1/webhooks", None),
            (lambda: c.webhooks.get("wh_1"), "GET", "/v1/webhooks/wh_1", None),
            (lambda: c.webhooks.update("wh_1", {"is_active": False}), "PATCH", "/v1/webhooks/wh_1", {"is_active": False}),
            (lambda: c.webhooks.delete("wh_1"), "DELETE", "/v1/webhooks/wh_1", None),
            (lambda: c.webhooks.test("wh_1"), "POST", "/v1/webhooks/wh_1/test", None),
            (lambda: c.webhooks.list_event_types(), "GET", "/v1/webhooks/events", None),
            (lambda: c.webhooks.list_deliveries(webhook_id="wh_1"), "GET", "/v1/webhooks/deliveries?webhook_id=wh_1", None),
            (lambda: c.webhooks.list_deliveries(webhook_id="wh_1", status="failed"), "GET", "/v1/webhooks/deliveries?webhook_id=wh_1&status=failed", None),
            (lambda: c.webhooks.replay_failed("wh_1"), "POST", "/v1/webhooks/wh_1/replay-failed", None),
            (lambda: c.webhooks.rotate_secret("wh_1"), "POST", "/v1/webhooks/wh_1/rotate-secret", {}),
            (lambda: c.webhooks.rotate_secret("wh_1", keep_old_hours=0), "POST", "/v1/webhooks/wh_1/rotate-secret", {"keep_old_hours": 0}),
            (lambda: c.emails.resend("msg_1"), "POST", "/v1/emails/msg_1/resend", {}),
            (lambda: c.emails.resend("msg_1", to="jane@example.com"), "POST", "/v1/emails/msg_1/resend", {"to": "jane@example.com"}),
            (lambda: c.webhooks.replay_delivery("whd_1"), "POST", "/v1/webhooks/deliveries/whd_1/replay", None),
            (lambda: c.streams.list(), "GET", "/v1/streams", None),
            (lambda: c.streams.create({"name": "receipts", "description": "Order receipts"}), "POST", "/v1/streams", {"name": "receipts", "description": "Order receipts"}),
            (lambda: c.streams.get("receipts"), "GET", "/v1/streams/receipts", None),
            (lambda: c.streams.update("receipts", {"description": "Receipts and invoices"}), "PATCH", "/v1/streams/receipts", {"description": "Receipts and invoices"}),
            (lambda: c.streams.delete("receipts"), "DELETE", "/v1/streams/receipts", None),
            (lambda: c.inbound.list(q="order", limit=10), "GET", "/v1/inbound?q=order&limit=10", None),
            (lambda: c.inbound.get("inb_1"), "GET", "/v1/inbound/inb_1", None),
            (lambda: c.inbound.forward("inb_1", {"to": "jane@example.com"}), "POST", "/v1/inbound/inb_1/forward", {"to": "jane@example.com"}),
            (lambda: c.forwarding_rules.create({"recipient": "support@reply.acme.com", "forward_to": ["team@acme.com"]}), "POST", "/v1/forwarding-rules", {"recipient": "support@reply.acme.com", "forward_to": ["team@acme.com"]}),
            (lambda: c.forwarding_rules.list(), "GET", "/v1/forwarding-rules", None),
            (lambda: c.forwarding_rules.get("fwd_1"), "GET", "/v1/forwarding-rules/fwd_1", None),
            (lambda: c.forwarding_rules.update("fwd_1", {"from_contains": "@stripe.com"}), "PATCH", "/v1/forwarding-rules/fwd_1", {"from_contains": "@stripe.com"}),
            (lambda: c.forwarding_rules.delete("fwd_1"), "DELETE", "/v1/forwarding-rules/fwd_1", None),
            (lambda: c.api_keys.create({"name": "Billing service", "scope": "sending_access", "environment": "live", "expires_in_days": 90, "domain_id": "dom_1", "stream": "receipts"}), "POST", "/v1/api-keys", {"name": "Billing service", "scope": "sending_access", "environment": "live", "expires_in_days": 90, "domain_id": "dom_1", "stream": "receipts"}),
            (lambda: c.api_keys.list(limit=10), "GET", "/v1/api-keys?limit=10", None),
            (lambda: c.api_keys.pause("key_1"), "POST", "/v1/api-keys/key_1/pause", None),
            (lambda: c.api_keys.resume("key_1"), "POST", "/v1/api-keys/key_1/resume", None),
            (lambda: c.api_keys.revoke("key_1"), "POST", "/v1/api-keys/key_1/revoke", None),
            (lambda: c.api_keys.delete("key_1"), "DELETE", "/v1/api-keys/key_1", None),
            (lambda: c.credits.get(), "GET", "/v1/credits", None),
            (lambda: c.credits.get(tz="Asia/Jakarta"), "GET", "/v1/credits?tz=Asia%2FJakarta", None),
            (lambda: c.credits.list_ledger(limit=50, offset=50), "GET", "/v1/credits/ledger?limit=50&offset=50", None),
            (lambda: c.workspaces.usage(), "GET", "/v1/workspaces/usage", None),
            (lambda: c.workspaces.list_audit_log(type="account", limit=50), "GET", "/v1/workspaces/audit-log?type=account&limit=50", None),
        ]
        for invoke, method, path, body in routes:
            with self.subTest(f"{method} {path}"):
                self.api.calls.clear()
                self.assertEqual(invoke(), {"ok": True})
                [call] = self.api.calls
                self.assertEqual((call["method"], call["raw_path"], call["body"]), (method, path, body))
                self.assertEqual(call["headers"]["authorization"], f"Bearer {KEY}")
                self.assertEqual(call["headers"].get("content-type"), None if body is None else "application/json")


class MarketingTest(unittest.TestCase):
    """Audience, broadcasts, automations, events, inboxes, analytics and domain tracking."""

    def setUp(self) -> None:
        self.api = FakeAPI()
        self.addCleanup(self.api.close)
        self.client = Postilon(KEY, base_url=self.api.url)

    def test_routes(self) -> None:
        c = self.client
        steps: Any = [{"key": "wait", "type": "delay", "config": {"duration": "3 days"}}]
        branched: List[AutomationStep] = [
            {
                "key": "is_pro",
                "type": "condition",
                "config": {"type": "rule", "field": "event.plan", "operator": "eq", "value": "pro"},
                "branches": {
                    "condition_met": [
                        {
                            "key": "has_plan",
                            "type": "condition",
                            "config": {"type": "rule", "field": "contact.plan", "operator": "exists"},
                            "branches": {"condition_met": [], "condition_not_met": []},
                        }
                    ],
                    "condition_not_met": [{"key": "wait", "type": "delay", "config": {"duration": "3 days"}}],
                },
            }
        ]
        contact_steps: List[AutomationStep] = [
            {"key": "join", "type": "add_to_segment", "config": {"segment_id": "seg_1"}},
            {"key": "mark", "type": "contact_update", "config": {"first_name": "Ann", "properties": {"plan": "pro", "trial_ends": None}}},
        ]
        more_steps: List[AutomationStep] = [
            {"key": "once", "type": "skip_repeats", "config": {"skip": "for", "duration": "7 days"}},
            {"key": "wait", "type": "wait_for_event", "config": {"event_name": "order.paid", "timeout": "1 day", "filter_rule": {"type": "rule", "field": "event.order_id", "operator": "eq", "value": {"var": "event.order_id"}}}},
            {"key": "save", "type": "contact_update", "config": {"first_name": {"var": "event.first_name"}, "properties": {"plan": {"var": "event.plan"}}}},
            {"key": "stop", "type": "topic_update", "config": {"topic_id": "top_1", "subscription": "opt_out"}},
            {"key": "remove", "type": "contact_delete", "config": {}},
        ]
        routes: List[Tuple[Callable[[], Any], str, str, Any]] = [
            # Domain tracking
            (lambda: c.domains.get_connect_link("dom_1"), "GET", "/v1/domains/dom_1/connect-link", None),
            (lambda: c.domains.get_tracking("dom_1"), "GET", "/v1/domains/dom_1/tracking", None),
            (lambda: c.domains.set_tracking("dom_1", "links"), "PUT", "/v1/domains/dom_1/tracking", {"subdomain": "links"}),
            (lambda: c.domains.verify_tracking("dom_1"), "POST", "/v1/domains/dom_1/tracking/verify", None),
            (lambda: c.domains.delete_tracking("dom_1"), "DELETE", "/v1/domains/dom_1/tracking", None),
            # Analytics
            (lambda: c.analytics.get(), "GET", "/v1/analytics", None),
            (lambda: c.analytics.get(from_="2026-12-01", to="2026-12-07", tz="Asia/Jakarta", domain="acme.com", stream="receipts"), "GET", "/v1/analytics?from=2026-12-01&to=2026-12-07&tz=Asia%2FJakarta&stream=receipts&domain=acme.com", None),
            (lambda: c.analytics.get(days=7, status="bounced", source="smtp"), "GET", "/v1/analytics?days=7&status=bounced&source=smtp", None),
            # Contacts
            (lambda: c.contacts.create({"email": "jane@example.com", "properties": {"plan": "pro"}, "segments": [{"id": "seg_1"}]}), "POST", "/v1/contacts", {"email": "jane@example.com", "properties": {"plan": "pro"}, "segments": [{"id": "seg_1"}]}),
            (lambda: c.contacts.list(q="jane", segment_id="seg_1", limit=10, offset=20), "GET", "/v1/contacts?q=jane&segment_id=seg_1&limit=10&offset=20", None),
            (lambda: c.contacts.get("jane@example.com"), "GET", "/v1/contacts/jane%40example.com", None),
            (lambda: c.contacts.update("con_1", {"unsubscribed": True, "properties": {"plan": None}}), "PATCH", "/v1/contacts/con_1", {"unsubscribed": True, "properties": {"plan": None}}),
            (lambda: c.contacts.delete("con_1"), "DELETE", "/v1/contacts/con_1", None),
            (lambda: c.contacts.list_segments("con_1"), "GET", "/v1/contacts/con_1/segments", None),
            (lambda: c.contacts.add_to_segment("jane@example.com", "seg_1"), "POST", "/v1/contacts/jane%40example.com/segments/seg_1", None),
            (lambda: c.contacts.remove_from_segment("con_1", "seg_1"), "DELETE", "/v1/contacts/con_1/segments/seg_1", None),
            (lambda: c.contacts.list_topics("con_1"), "GET", "/v1/contacts/con_1/topics", None),
            (lambda: c.contacts.list_consents("con_1", limit=5), "GET", "/v1/contacts/con_1/consents?limit=5", None),
            (lambda: c.contacts.update_topics("con_1", [{"id": "top_1", "subscription": "opt_out"}]), "PATCH", "/v1/contacts/con_1/topics", {"topics": [{"id": "top_1", "subscription": "opt_out"}]}),
            (lambda: c.contacts.list_imports(), "GET", "/v1/contacts/imports", None),
            (lambda: c.contacts.get_import("imp_1"), "GET", "/v1/contacts/imports/imp_1", None),
            # Contact properties
            (lambda: c.contact_properties.create({"key": "plan", "type": "string", "fallback_value": "free"}), "POST", "/v1/contact-properties", {"key": "plan", "type": "string", "fallback_value": "free"}),
            (lambda: c.contact_properties.list(), "GET", "/v1/contact-properties", None),
            (lambda: c.contact_properties.get("prop_1"), "GET", "/v1/contact-properties/prop_1", None),
            (lambda: c.contact_properties.update("prop_1", {"fallback_value": None}), "PATCH", "/v1/contact-properties/prop_1", {"fallback_value": None}),
            (lambda: c.contact_properties.delete("prop_1"), "DELETE", "/v1/contact-properties/prop_1", None),
            # Segments
            (lambda: c.segments.create({"name": "Customers"}), "POST", "/v1/segments", {"name": "Customers"}),
            (lambda: c.segments.preview({"type": "rule", "field": "contact.email", "operator": "exists"}), "POST", "/v1/segments/preview", {"conditions": {"type": "rule", "field": "contact.email", "operator": "exists"}}),
            (lambda: c.segments.list(), "GET", "/v1/segments", None),
            (lambda: c.segments.get("seg_1"), "GET", "/v1/segments/seg_1", None),
            (lambda: c.segments.update("seg_1", {"name": "Paying customers"}), "PATCH", "/v1/segments/seg_1", {"name": "Paying customers"}),
            (lambda: c.segments.delete("seg_1"), "DELETE", "/v1/segments/seg_1", None),
            (lambda: c.segments.list_contacts("seg_1", limit=5), "GET", "/v1/segments/seg_1/contacts?limit=5", None),
            # Topics
            (lambda: c.topics.create({"name": "Product news", "default_subscription": "opt_in", "visibility": "public"}), "POST", "/v1/topics", {"name": "Product news", "default_subscription": "opt_in", "visibility": "public"}),
            (lambda: c.topics.list(), "GET", "/v1/topics", None),
            (lambda: c.topics.get("top_1"), "GET", "/v1/topics/top_1", None),
            (lambda: c.topics.update("top_1", {"description": "Monthly"}), "PATCH", "/v1/topics/top_1", {"description": "Monthly"}),
            (lambda: c.topics.delete("top_1"), "DELETE", "/v1/topics/top_1", None),
            # Forms
            (lambda: c.forms.create({"name": "Newsletter", "confirmation": {"from": "news@acme.com"}}), "POST", "/v1/forms", {"name": "Newsletter", "confirmation": {"from": "news@acme.com"}}),
            (lambda: c.forms.list(), "GET", "/v1/forms", None),
            (lambda: c.forms.get("frm_1"), "GET", "/v1/forms/frm_1", None),
            (lambda: c.forms.update("frm_1", {"status": "paused"}), "PATCH", "/v1/forms/frm_1", {"status": "paused"}),
            (lambda: c.forms.delete("frm_1"), "DELETE", "/v1/forms/frm_1", None),
            (lambda: c.forms.list_submissions("frm_1", status="pending", limit=5), "GET", "/v1/forms/frm_1/submissions?status=pending&limit=5", None),
            # Marketing
            (lambda: c.marketing.usage(), "GET", "/v1/marketing/usage", None),
            (lambda: c.marketing.get_settings(), "GET", "/v1/marketing/settings", None),
            (lambda: c.marketing.update_settings({"postal_address": "Acme, Jakarta"}), "PUT", "/v1/marketing/settings", {"postal_address": "Acme, Jakarta"}),
            (lambda: c.marketing.update_settings({"contact_limit": None}), "PUT", "/v1/marketing/settings", {"contact_limit": None}),
            # Broadcasts
            (lambda: c.broadcasts.create({"name": "News", "from": "news@acme.com", "segment_id": "seg_1", "send": True, "scheduled_at": "2026-12-24T09:00:00+07:00"}), "POST", "/v1/broadcasts", {"name": "News", "from": "news@acme.com", "segment_id": "seg_1", "send": True, "scheduled_at": "2026-12-24T09:00:00+07:00"}),
            (lambda: c.broadcasts.list(limit=10), "GET", "/v1/broadcasts?limit=10", None),
            (lambda: c.broadcasts.get("bc_1"), "GET", "/v1/broadcasts/bc_1", None),
            (lambda: c.broadcasts.update("bc_1", {"subject": "December news", "design": None}), "PATCH", "/v1/broadcasts/bc_1", {"subject": "December news", "design": None}),
            (lambda: c.broadcasts.update("bc_1", {"ab_test": {"subject": "Or this?", "sample_percent": 40}}), "PATCH", "/v1/broadcasts/bc_1", {"ab_test": {"subject": "Or this?", "sample_percent": 40}}),
            (lambda: c.broadcasts.update("bc_1", {"ab_test": None}), "PATCH", "/v1/broadcasts/bc_1", {"ab_test": None}),
            (lambda: c.broadcasts.delete("bc_1"), "DELETE", "/v1/broadcasts/bc_1", None),
            (lambda: c.broadcasts.send("bc_1"), "POST", "/v1/broadcasts/bc_1/send", None),
            (lambda: c.broadcasts.send("bc_1", scheduled_at="2026-12-24T09:00:00+07:00"), "POST", "/v1/broadcasts/bc_1/send", {"scheduled_at": "2026-12-24T09:00:00+07:00"}),
            (lambda: c.broadcasts.cancel("bc_1"), "POST", "/v1/broadcasts/bc_1/cancel", None),
            (lambda: c.broadcasts.choose_winner("bc_1", "b"), "POST", "/v1/broadcasts/bc_1/winner", {"winner": "b"}),
            (lambda: c.broadcasts.duplicate("bc_1"), "POST", "/v1/broadcasts/bc_1/duplicate", None),
            (lambda: c.broadcasts.test("bc_1", ["me@acme.com"]), "POST", "/v1/broadcasts/bc_1/test", {"to": ["me@acme.com"]}),
            (lambda: c.broadcasts.list_recipients("bc_1", status="bounced", offset=100), "GET", "/v1/broadcasts/bc_1/recipients?status=bounced&offset=100", None),
            # Automations
            (lambda: c.automations.create({"name": "Welcome", "trigger": {"type": "event", "event_name": "user.created"}, "steps": steps, "status": "active"}), "POST", "/v1/automations", {"name": "Welcome", "trigger": {"type": "event", "event_name": "user.created"}, "steps": steps, "status": "active"}),
            (lambda: c.automations.list(status="active"), "GET", "/v1/automations?status=active", None),
            (lambda: c.automations.get("aut_1"), "GET", "/v1/automations/aut_1", None),
            (lambda: c.automations.update("aut_1", {"name": "Welcome series"}), "PATCH", "/v1/automations/aut_1", {"name": "Welcome series"}),
            (lambda: c.automations.delete("aut_1"), "DELETE", "/v1/automations/aut_1", None),
            (lambda: c.automations.duplicate("aut_1"), "POST", "/v1/automations/aut_1/duplicate", None),
            (lambda: c.automations.activate("aut_1"), "POST", "/v1/automations/aut_1/activate", None),
            (lambda: c.automations.pause("aut_1"), "POST", "/v1/automations/aut_1/pause", None),
            (lambda: c.automations.test_step("aut_1", "upgrade", ["me@acme.com"], payload={"plan": "free"}), "POST", "/v1/automations/aut_1/steps/upgrade/test", {"to": ["me@acme.com"], "payload": {"plan": "free"}}),
            (lambda: c.automations.test_step("aut_1", "upgrade", ["me@acme.com"]), "POST", "/v1/automations/aut_1/steps/upgrade/test", {"to": ["me@acme.com"]}),
            (lambda: c.automations.update("aut_1", {"steps": branched}), "PATCH", "/v1/automations/aut_1", {"steps": branched}),
            (lambda: c.automations.update("aut_1", {"steps": contact_steps}), "PATCH", "/v1/automations/aut_1", {"steps": contact_steps}),
            (lambda: c.automations.update("aut_1", {"steps": more_steps}), "PATCH", "/v1/automations/aut_1", {"steps": more_steps}),
            (lambda: c.automations.list_runs("aut_1", status=["running", "failed"], limit=20), "GET", "/v1/automations/aut_1/runs?status=running%2Cfailed&limit=20", None),
            (lambda: c.automations.get_run("aut_1", "run_1"), "GET", "/v1/automations/aut_1/runs/run_1", None),
            (lambda: c.automations.cancel_run("aut_1", "run_1"), "POST", "/v1/automations/aut_1/runs/run_1/cancel", None),
            (lambda: c.automations.retry_run("aut_1", "run_1"), "POST", "/v1/automations/aut_1/runs/run_1/retry", None),
            # Events
            (lambda: c.events.create({"name": "user.created", "schema": {"plan": "string"}}), "POST", "/v1/events", {"name": "user.created", "schema": {"plan": "string"}}),
            (lambda: c.events.list(), "GET", "/v1/events", None),
            (lambda: c.events.get("user.created"), "GET", "/v1/events/user.created", None),
            (lambda: c.events.update("user.created", {"schema": {"plan": "string", "amount": "number"}}), "PATCH", "/v1/events/user.created", {"schema": {"plan": "string", "amount": "number"}}),
            (lambda: c.events.delete("cev_1"), "DELETE", "/v1/events/cev_1", None),
            (lambda: c.events.send({"event": "user.created", "contact_id": "con_1"}), "POST", "/v1/events/send", {"event": "user.created", "contact_id": "con_1"}),
            # Inboxes
            (lambda: c.inboxes.create({"email_address": "support@reply.acme.com", "name": "Support", "from_name": "Acme Support"}), "POST", "/v1/inboxes", {"email_address": "support@reply.acme.com", "name": "Support", "from_name": "Acme Support"}),
            (lambda: c.inboxes.list(), "GET", "/v1/inboxes", None),
            (lambda: c.inboxes.get("support@reply.acme.com"), "GET", "/v1/inboxes/support%40reply.acme.com", None),
            (lambda: c.inboxes.update("ibx_1", {"from_name": ""}), "PATCH", "/v1/inboxes/ibx_1", {"from_name": ""}),
            (lambda: c.inboxes.delete("ibx_1"), "DELETE", "/v1/inboxes/ibx_1", None),
            (lambda: c.inboxes.send("ibx_1", {"to": "jane@example.com", "subject": "Hi", "text": "Hello"}), "POST", "/v1/inboxes/ibx_1/emails", {"to": "jane@example.com", "subject": "Hi", "text": "Hello"}),
            (lambda: c.inboxes.list_threads("ibx_1"), "GET", "/v1/inboxes/ibx_1/threads", None),
            (lambda: c.inboxes.list_threads("ibx_1", folders=["inbox", "archive"], labels=["lbl_1", "lbl_2"], read=False, q="order", limit=10, offset=10), "GET", "/v1/inboxes/ibx_1/threads?folders=inbox%2Carchive&labels=lbl_1%2Clbl_2&read=false&q=order&limit=10&offset=10", None),
            (lambda: c.inboxes.search_threads("ibx_1", "refund", folders=["spam"], read=True), "GET", "/v1/inboxes/ibx_1/threads/search?query=refund&folders=spam&read=true", None),
            (lambda: c.inboxes.get_thread("ibx_1", "thr_1"), "GET", "/v1/inboxes/ibx_1/threads/thr_1", None),
            (lambda: c.inboxes.update_thread("ibx_1", "thr_1", {"read": True, "folder": "archive"}), "PATCH", "/v1/inboxes/ibx_1/threads/thr_1", {"read": True, "folder": "archive"}),
            (lambda: c.inboxes.delete_thread("ibx_1", "thr_1"), "DELETE", "/v1/inboxes/ibx_1/threads/thr_1", None),
            (lambda: c.inboxes.list_thread_emails("ibx_1", "thr_1"), "GET", "/v1/inboxes/ibx_1/threads/thr_1/emails", None),
            (lambda: c.inboxes.get_thread_email("ibx_1", "thr_1", "inb_1"), "GET", "/v1/inboxes/ibx_1/threads/thr_1/emails/inb_1", None),
            (lambda: c.inboxes.reply("ibx_1", "thr_1", "inb_1", {"text": "On it.", "reply_all": True}), "POST", "/v1/inboxes/ibx_1/threads/thr_1/emails/inb_1/reply", {"text": "On it.", "reply_all": True}),
            (lambda: c.inboxes.update_thread("ibx_1", "thr_1", {"assignee_email": None}), "PATCH", "/v1/inboxes/ibx_1/threads/thr_1", {"assignee_email": None}),
            (lambda: c.inboxes.list_threads("ibx_1", assignee="ann@acme.com"), "GET", "/v1/inboxes/ibx_1/threads?assignee=ann%40acme.com", None),
            (lambda: c.inboxes.search_threads("ibx_1", "refund", assignee="none"), "GET", "/v1/inboxes/ibx_1/threads/search?query=refund&assignee=none", None),
            (lambda: c.inboxes.forward("ibx_1", "thr_1", "inb_1", {"to": "finance@acme.com", "text": "FYI"}), "POST", "/v1/inboxes/ibx_1/threads/thr_1/emails/inb_1/forward", {"to": "finance@acme.com", "text": "FYI"}),
            (lambda: c.inboxes.create_draft("ibx_1", {"thread_id": "thr_1", "reply_to_email_id": "inb_1", "text": "On it."}), "POST", "/v1/inboxes/ibx_1/drafts", {"thread_id": "thr_1", "reply_to_email_id": "inb_1", "text": "On it."}),
            (lambda: c.inboxes.list_drafts("ibx_1", thread_id="thr_1", limit=10), "GET", "/v1/inboxes/ibx_1/drafts?thread_id=thr_1&limit=10", None),
            (lambda: c.inboxes.get_draft("ibx_1", "drf_1"), "GET", "/v1/inboxes/ibx_1/drafts/drf_1", None),
            (lambda: c.inboxes.update_draft("ibx_1", "drf_1", {"subject": "Refund"}), "PATCH", "/v1/inboxes/ibx_1/drafts/drf_1", {"subject": "Refund"}),
            (lambda: c.inboxes.delete_draft("ibx_1", "drf_1"), "DELETE", "/v1/inboxes/ibx_1/drafts/drf_1", None),
            (lambda: c.inboxes.send_draft("ibx_1", "drf_1", expected_updated_at="2026-12-23T08:00:00Z"), "POST", "/v1/inboxes/ibx_1/drafts/drf_1/send", {"expected_updated_at": "2026-12-23T08:00:00Z"}),
            (lambda: c.inboxes.add_draft_attachment("ibx_1", "drf_1", "a.txt", b"hi", content_id="a"), "POST", "/v1/inboxes/ibx_1/drafts/drf_1/attachments", {"filename": "a.txt", "content": "aGk=", "content_id": "a"}),
            (lambda: c.inboxes.delete_draft_attachment("ibx_1", "drf_1", "att_1"), "DELETE", "/v1/inboxes/ibx_1/drafts/drf_1/attachments/att_1", None),
            (lambda: c.inboxes.send_draft("ibx_1", "drf_1"), "POST", "/v1/inboxes/ibx_1/drafts/drf_1/send", None),
            (lambda: c.inboxes.add_thread_labels("ibx_1", "thr_1", ["lbl_1"]), "POST", "/v1/inboxes/ibx_1/threads/thr_1/labels", {"labels": ["lbl_1"]}),
            (lambda: c.inboxes.set_thread_labels("ibx_1", "thr_1", []), "PUT", "/v1/inboxes/ibx_1/threads/thr_1/labels", {"labels": []}),
            (lambda: c.inboxes.remove_thread_label("ibx_1", "thr_1", "lbl_1"), "DELETE", "/v1/inboxes/ibx_1/threads/thr_1/labels/lbl_1", None),
            (lambda: c.inboxes.create_label("ibx_1", {"name": "Urgent", "color": "#D93025"}), "POST", "/v1/inboxes/ibx_1/labels", {"name": "Urgent", "color": "#D93025"}),
            (lambda: c.inboxes.list_labels("ibx_1"), "GET", "/v1/inboxes/ibx_1/labels", None),
            (lambda: c.inboxes.update_label("ibx_1", "lbl_1", {"name": "Later"}), "PATCH", "/v1/inboxes/ibx_1/labels/lbl_1", {"name": "Later"}),
            (lambda: c.inboxes.delete_label("ibx_1", "lbl_1"), "DELETE", "/v1/inboxes/ibx_1/labels/lbl_1", None),
        ]
        for invoke, method, path, body in routes:
            with self.subTest(f"{method} {path}"):
                self.api.calls.clear()
                self.assertEqual(invoke(), {"ok": True})
                [call] = self.api.calls
                self.assertEqual((call["method"], call["raw_path"], call["body"]), (method, path, body))
                self.assertEqual(call["headers"]["authorization"], f"Bearer {KEY}")
                self.assertEqual(call["headers"].get("content-type"), None if body is None else "application/json")
                self.assertNotIn("idempotency-key", call["headers"])

    def test_idempotency_keys(self) -> None:
        c = self.client
        cases: List[Tuple[Callable[[], Any], str]] = [
            (lambda: c.events.send({"event": "user.created", "email": "steve@example.com", "payload": {"plan": "pro"}}, idempotency_key="signup-usr_123"), "/v1/events/send"),
            (lambda: c.inboxes.send("ibx_1", {"to": ["jane@example.com"], "subject": "Hi", "html": "<p>Hi</p>"}, idempotency_key="signup-usr_123"), "/v1/inboxes/ibx_1/emails"),
            (lambda: c.inbound.forward("inb_1", {"to": ["jane@example.com"]}, idempotency_key="signup-usr_123"), "/v1/inbound/inb_1/forward"),
            (lambda: c.inboxes.reply("ibx_1", "thr_1", "inb_1", {"text": "Thanks"}, idempotency_key="signup-usr_123"), "/v1/inboxes/ibx_1/threads/thr_1/emails/inb_1/reply"),
        ]
        for invoke, path in cases:
            with self.subTest(path):
                self.api.calls.clear()
                invoke()
                [call] = self.api.calls
                self.assertEqual((call["method"], call["path"]), ("POST", path))
                self.assertEqual(call["headers"]["idempotency-key"], "signup-usr_123")

    def test_import_csv_as_multipart(self) -> None:
        imported = {"id": "imp_1", "status": "completed", "rows": 2, "created": 2}
        self.api.respond = lambda call: json_response(201, imported)
        csv = "Email,Plan\njane@example.com,pro\n"
        res = self.client.contacts.import_csv(
            csv,
            filename='my "list".csv',
            column_map={"email": "Email", "properties": {"plan": "Plan"}},
            on_conflict="skip",
            segments=[{"id": "seg_1"}],
            topics=[{"id": "top_1", "subscription": "opt_in"}],
        )
        self.assertEqual(res, imported)
        [call] = self.api.calls
        self.assertEqual((call["method"], call["path"]), ("POST", "/v1/contacts/imports"))
        content_type = call["headers"]["content-type"]
        self.assertTrue(content_type.startswith("multipart/form-data; boundary="))
        message = email.message_from_bytes(b"Content-Type: " + content_type.encode() + b"\r\n\r\n" + call["body"], policy=email.policy.HTTP)
        parts = {part.get_param("name", header="content-disposition"): part for part in message.iter_parts()}
        self.assertEqual(sorted(parts), ["column_map", "file", "on_conflict", "segments", "topics"])
        self.assertEqual(json.loads(parts["column_map"].get_content()), {"email": "Email", "properties": {"plan": "Plan"}})
        self.assertEqual(parts["on_conflict"].get_content().strip(), "skip")
        self.assertEqual(json.loads(parts["segments"].get_content()), [{"id": "seg_1"}])
        self.assertEqual(json.loads(parts["topics"].get_content()), [{"id": "top_1", "subscription": "opt_in"}])
        self.assertEqual(parts["file"].get_filename(), 'my "list".csv')
        self.assertEqual(parts["file"].get_payload(decode=True), csv.encode())

    def test_import_csv_sends_only_the_file_by_default(self) -> None:
        self.client.contacts.import_csv(b"email\njane@example.com\n")
        [call] = self.api.calls
        self.assertIn(b'name="file"; filename="contacts.csv"', call["body"])
        self.assertNotIn(b"column_map", call["body"])

    def test_suppressions_as_csv(self) -> None:
        imported = {"rows": 1, "added": 1, "existing": 0, "invalid": 0}
        self.api.respond = lambda call: json_response(200, imported)
        self.assertEqual(self.client.suppressions.import_csv("email\njane@example.com\n", reason="hard_bounce"), imported)
        [call] = self.api.calls
        self.assertEqual((call["method"], call["path"]), ("POST", "/v1/suppressions/import"))
        self.assertIn(b'name="file"; filename="suppressions.csv"', call["body"])
        self.assertIn(b'name="reason"\r\n\r\nhard_bounce\r\n', call["body"])
        self.assertNotIn(b'name="stream"', call["body"])

    def test_marketing_errors(self) -> None:
        cases: List[Tuple[int, str, Callable[[], Any]]] = [
            (403, "marketing_limit_reached", lambda: self.client.contacts.create({"email": "jane@example.com"})),
            (402, "card_required", lambda: self.client.broadcasts.send("bc_1")),
            (409, "broadcast_not_editable", lambda: self.client.broadcasts.update("bc_1", {"subject": "s"})),
            (403, "live_key_required", lambda: self.client.inboxes.send("ibx_1", {"to": "a@example.com", "subject": "s", "text": "t"})),
            (422, "validation_error", lambda: self.client.automations.retry_run("aut_1", "run_1")),
            (429, "marketing_limit_reached", lambda: self.client.automations.retry_run("aut_1", "run_1")),
        ]
        for status, code, invoke in cases:
            with self.subTest(code):
                error = json_response(status, {"error": {"code": code, "message": "Refused."}})
                self.api.respond = lambda call: error
                with self.assertRaises(PostilonError) as ctx:
                    invoke()
                self.assertEqual((ctx.exception.status, ctx.exception.code), (status, code))


class TypesTest(unittest.TestCase):
    """Payloads as the server writes them, read through the TypedDicts."""

    def test_run_step_changes(self) -> None:
        run = cast(AutomationRun, json.loads(
            '{"id":"run_1","status":"completed","steps":['
            '{"key":"join","type":"add_to_segment","status":"completed","segment_id":"seg_1","started_at":"2026-12-01T09:00:00Z","completed_at":"2026-12-01T09:00:00Z"},'
            '{"key":"mark","type":"contact_update","status":"completed","changes":{"first_name":"Ann","properties":{"plan":"pro","trial_ends":null}},"started_at":"2026-12-01T09:00:00Z","completed_at":"2026-12-01T09:00:00Z"},'
            '{"key":"again","type":"contact_update","status":"completed","reason":"no_change","started_at":"2026-12-01T09:00:00Z","completed_at":"2026-12-01T09:00:00Z"}]}'
        ))
        join, mark, again = run["steps"]
        self.assertEqual(join["segment_id"], "seg_1")
        changes = mark["changes"]
        self.assertEqual((changes["first_name"], changes["properties"]), ("Ann", {"plan": "pro", "trial_ends": None}))
        self.assertNotIn("changes", again)
        self.assertEqual(again["reason"], "no_change")

    def test_run_waits_and_retry(self) -> None:
        run = cast(AutomationRun, json.loads(
            '{"id":"run_3","status":"running","retry_of":"run_1","wait_events":{"payment.succeeded":{"amount":42}},"steps":['
            '{"key":"wait","type":"wait_for_event","status":"completed","reason":"received","event_name":"payment.succeeded","until":"2026-12-04T09:00:00Z","started_at":"2026-12-01T09:00:00Z","completed_at":"2026-12-02T09:00:00Z"},'
            '{"key":"stop","type":"topic_update","status":"completed","topic_id":"top_1","subscription":"opt_out","started_at":"2026-12-02T09:00:00Z","completed_at":"2026-12-02T09:00:00Z"},'
            '{"key":"wait_again","type":"wait_for_event","status":"waiting","event_name":"order.shipped","until":"2026-12-05T09:00:00Z","started_at":"2026-12-02T09:00:00Z","completed_at":null}]}'
        ))
        wait, stop, waiting = run["steps"]
        self.assertEqual((wait["reason"], wait["event_name"], waiting["status"], waiting["until"]), ("received", "payment.succeeded", "waiting", "2026-12-05T09:00:00Z"))
        self.assertEqual((stop["topic_id"], stop["subscription"]), ("top_1", "opt_out"))
        self.assertEqual((run["wait_events"]["payment.succeeded"]["amount"], run["retry_of"]), (42, "run_1"))
        self.assertNotIn("retried_run_id", run)

    def test_inbox_event_data(self) -> None:
        thread = '{"object":"inbox_thread","id":"thr_1","inbox_id":"ibx_1","subject":"Invoice","folder":"inbox","labels":[],"read":false,"from":"Jane <jane@example.com>","to":["support@reply.acme.com"],"email_count":1,"unread_count":1,"has_attachment":true,"snippet":"Hi","received_at":"2026-12-20T09:14:02Z","created_at":"2026-12-20T09:14:02Z"}'
        event = cast(WebhookEvent, json.loads(
            '{"id":"evt_1","type":"inbox.email.received","created_at":"2026-12-20T09:14:02Z","workspace_id":"ws_1","data":{"source":"system","inbox_id":"ibx_1","thread_id":"thr_1","email_id":"inb_1","thread":'
            + thread
            + ',"email":{"id":"inb_1","direction":"inbound","from":"Jane <jane@example.com>","to":["support@reply.acme.com"],"cc":[],"bcc":[],"reply_to":[],"subject":"Invoice","message_id":"<a@example.com>","attachments":[{"index":0,"filename":"invoice.pdf","content_type":"application/pdf","size":48213}],"read":false,"received_at":"2026-12-20T09:14:02Z"}}}'
        ))
        data = cast(InboxEventData, event["data"])
        self.assertEqual((data["source"], data["thread"]["unread_count"], data["email"]["from"], data["email"]["attachments"][0]["size"]), ("system", 1, "Jane <jane@example.com>", 48213))

        event = cast(WebhookEvent, json.loads(
            '{"id":"evt_2","type":"inbox.thread.labels.updated","created_at":"2026-12-20T09:15:00Z","workspace_id":"ws_1","data":{"source":"api","inbox_id":"ibx_1","thread_id":"thr_1","thread":'
            + thread
            + ',"added":[{"id":"lbl_1","name":"Billing","color":"#F76B15","created_at":"2026-12-01T09:00:00Z"}],"removed":[]}}'
        ))
        data = cast(InboxEventData, event["data"])
        self.assertEqual((data["added"][0]["name"], data["removed"]), ("Billing", []))

        event = cast(WebhookEvent, json.loads(
            '{"id":"evt_3","type":"inbox.thread.folder.updated","created_at":"2026-12-20T09:15:00Z","workspace_id":"ws_1","data":{"source":"dashboard","inbox_id":"ibx_1","thread_id":"thr_1","thread":'
            + thread
            + ',"from":"inbox","to":"archive"}}'
        ))
        data = cast(InboxEventData, event["data"])
        self.assertEqual((data["from"], data["to"]), ("inbox", "archive"))


class InboundTest(unittest.TestCase):
    def setUp(self) -> None:
        self.api = FakeAPI()
        self.addCleanup(self.api.close)
        self.client = Postilon(KEY, base_url=self.api.url)

    def test_attachment_and_raw_as_bytes(self) -> None:
        payload = bytes([0, 255, 1, 128])
        message = "Subject: hi\r\n\r\nGrüße".encode("utf-8")
        self.api.respond = lambda call: (200, {"Content-Type": "message/rfc822"}, message) if call["path"].endswith("/raw") else (200, {"Content-Type": "application/octet-stream"}, payload)
        self.assertEqual(self.client.inbound.attachment("inb_1", 0), payload)
        self.assertEqual(self.client.inbound.raw("inb_1"), message)
        self.assertEqual(self.api.calls[0]["raw_path"], "/v1/inbound/inb_1/attachments/0")

    def test_deleted_content_raises(self) -> None:
        self.api.respond = lambda call: json_response(410, {"error": {"code": "content_purged", "message": "Deleted after 30 days."}})
        with self.assertRaises(PostilonError) as ctx:
            self.client.inbound.attachment("inb_1", 0)
        self.assertEqual((ctx.exception.status, ctx.exception.code), (410, "content_purged"))


class ErrorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.api = FakeAPI()
        self.addCleanup(self.api.close)
        self.client = Postilon(KEY, base_url=self.api.url)

    def send(self) -> Any:
        return self.client.emails.send({"from": "a@acme.com", "to": "b@example.com", "subject": "s", "text": "t"})

    def test_status_code_and_message(self) -> None:
        msg = "Sender domain acme.com is not verified in this workspace."
        self.api.respond = lambda call: json_response(403, {"error": {"code": "domain_not_verified", "message": msg}})
        with self.assertRaises(PostilonError) as ctx:
            self.send()
        err = ctx.exception
        self.assertEqual((err.status, err.code, err.message, str(err), err.rate_limit_reset), (403, "domain_not_verified", msg, msg, None))

    def test_stream_errors(self) -> None:
        cases: List[Tuple[int, str, Callable[[], Any]]] = [
            (403, "stream_restricted", lambda: self.client.emails.send({"from": "a@acme.com", "to": "b@example.com", "subject": "s", "stream": "newsletter"})),
            (409, "stream_exists", lambda: self.client.streams.create({"name": "receipts"})),
            (409, "stream_in_use", lambda: self.client.streams.delete("receipts")),
        ]
        for status, code, invoke in cases:
            with self.subTest(code):
                error = json_response(status, {"error": {"code": code, "message": "Refused."}})
                self.api.respond = lambda call: error
                with self.assertRaises(PostilonError) as ctx:
                    invoke()
                self.assertEqual((ctx.exception.status, ctx.exception.code), (status, code))

    def test_template_and_reschedule_errors(self) -> None:
        cases: List[Tuple[int, str, Callable[[], Any]]] = [
            (422, "template_not_published", lambda: self.client.emails.send({"from": "a@acme.com", "to": "b@example.com", "template_id": "tmpl_1"})),
            (422, "missing_template_variable", lambda: self.client.emails.send({"from": "a@acme.com", "to": "b@example.com", "template_id": "tmpl_1"})),
            (422, "invalid_template_variable", lambda: self.client.emails.send({"from": "a@acme.com", "to": "b@example.com", "template_id": "tmpl_1", "variables": {"total": "many"}})),
            (400, "invalid_scheduled_at", lambda: self.client.emails.update("msg_1", {"scheduled_at": "tomorrow"})),
            (409, "cannot_reschedule", lambda: self.client.emails.update("msg_1", {"scheduled_at": "2026-11-02T09:00:00Z"})),
        ]
        for status, code, invoke in cases:
            with self.subTest(code):
                error = json_response(status, {"error": {"code": code, "message": "Refused."}})
                self.api.respond = lambda call: error
                with self.assertRaises(PostilonError) as ctx:
                    invoke()
                self.assertEqual((ctx.exception.status, ctx.exception.code), (status, code))

    def test_rate_limit_reset_on_429(self) -> None:
        self.api.respond = lambda call: json_response(429, {"error": {"code": "rate_limit_exceeded", "message": "Slow down."}}, {"X-RateLimit-Reset": "1761386404"})
        with self.assertRaises(PostilonError) as ctx:
            self.send()
        self.assertEqual((ctx.exception.code, ctx.exception.rate_limit_reset), ("rate_limit_exceeded", 1761386404))

    def test_no_reset_for_daily_limit(self) -> None:
        self.api.respond = lambda call: json_response(429, {"error": {"code": "daily_limit_reached", "message": "Daily limit."}}, {"X-RateLimit-Reset": "1761386404"})
        with self.assertRaises(PostilonError) as ctx:
            self.send()
        self.assertEqual((ctx.exception.code, ctx.exception.rate_limit_reset), ("daily_limit_reached", None))

    def test_non_json_error_is_http_error(self) -> None:
        self.api.respond = lambda call: (502, {"Content-Type": "text/html"}, b"<html>Bad gateway</html>")
        with self.assertRaises(PostilonError) as ctx:
            self.client.domains.list()
        self.assertEqual((ctx.exception.status, ctx.exception.code, ctx.exception.message), (502, "http_error", "HTTP 502"))

    def test_network_failures_pass_through(self) -> None:
        self.api.close()
        with self.assertRaises(urllib.error.URLError):
            self.client.emails.get("msg_1")


if __name__ == "__main__":
    unittest.main()
