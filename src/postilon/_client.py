import base64
import json
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import Any, Dict, List, Literal, Optional, Sequence, Tuple, Union, cast

from ._errors import error_from_response
from ._signature import verify_webhook_signature
from .types import (
    Analytics as AnalyticsResult,
    ApiKey,
    Automation,
    AutomationRun,
    Broadcast,
    BroadcastCancelResult,
    BroadcastTestResult,
    Contact,
    ContactImport,
    ContactProperty,
    CreateApiKeyParams,
    CreateApiKeyResponse,
    CreateAutomationParams,
    CreateBroadcastParams,
    CreateContactParams,
    CreateContactPropertyParams,
    CreateDomainParams,
    CreateEventParams,
    CreateDraftParams,
    CreateInboxParams,
    CreateLabelParams,
    CreateStreamParams,
    CreateSuppressionParams,
    CreateTemplateParams,
    CreateFormParams,
    CreateEditorSessionParams,
    CreateTopicParams,
    CreateWebhookParams,
    Credits as CreditsResult,
    CustomEvent,
    Deleted,
    Domain,
    DmarcReport,
    DomainConnectLink,
    DomainVerification,
    CheckEmailParams,
    Email,
    EmailEventPage,
    EmailCheck,
    EmailValidation,
    EmailValidationList,
    SharedEmail,
    FileObject,
    Folder,
    CreateForwardingRuleParams,
    ForwardingRule,
    ForwardInboundParams,
    ForwardParams,
    UpdateForwardingRuleParams,
    InboundEmail,
    Inbox,
    InboxDeleted,
    InboxDraft,
    InboxEmailParams,
    InboxEmailResponse,
    InboxLabel,
    InboxMessage,
    InboxThread,
    ListPage,
    MarketingSettings,
    MarketingUsage,
    ReplyParams,
    RunStatus,
    Segment,
    SegmentMembership,
    SegmentParams,
    SegmentRef,
    SendBatchParams,
    SendBatchResponse,
    SendEmailParams,
    SendEmailResponse,
    SendEventParams,
    SendEventResponse,
    Stream,
    Suppression,
    SuppressionImport,
    EditorSession,
    Template,
    TemplateVersion,
    Form,
    Topic,
    TopicChoice,
    TrackingDomain,
    UpdateAutomationParams,
    UpdateBroadcastParams,
    UpdateContactParams,
    UpdateContactPropertyParams,
    UpdateDomainParams,
    UpdateEmailParams,
    UpdateEventParams,
    UpdateDraftParams,
    UpdateInboxParams,
    UpdateLabelParams,
    UpdateMarketingSettingsParams,
    UpdateStreamParams,
    UpdateTemplateParams,
    UpdateThreadParams,
    UpdateSegmentParams,
    UpdateFormParams,
    UpdateTopicParams,
    UpdateWebhookParams,
    UploadFileParams,
    Webhook,
    WebhookDelivery,
    WorkspaceUsage,
)

DEFAULT_BASE_URL = "https://api.postilon.com"
USER_AGENT = "postilon-python/1.27.0"

Query = Dict[str, Union[str, int, None]]


def _id(value: str) -> str:
    return urllib.parse.quote(value, safe="")


def _multipart(fields: Dict[str, str], filename: str, content: bytes) -> Tuple[bytes, str]:
    """A ``multipart/form-data`` body with ``fields`` and the file in the field ``file``."""
    boundary = uuid.uuid4().hex
    parts: List[bytes] = []
    for name, value in fields.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode("utf-8"))
    quoted = filename.replace("\\", "\\\\").replace('"', '\\"').replace("\r", "").replace("\n", "")
    head = f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{quoted}"\r\nContent-Type: text/csv\r\n\r\n'
    parts.append(head.encode("utf-8") + content + f"\r\n--{boundary}--\r\n".encode("utf-8"))
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def _csv(values: Optional[Sequence[str]]) -> Optional[str]:
    return ",".join(values) if values is not None else None


def _bool(value: Optional[bool]) -> Optional[str]:
    return None if value is None else ("true" if value else "false")


class _Transport:
    def __init__(self, api_key: str, base_url: str, timeout: float) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    def request(
        self,
        method: str,
        path: str,
        *,
        query: Optional[Query] = None,
        body: Any = None,
        idempotency_key: Optional[str] = None,
        batch_validation: Optional[str] = None,
        raw: bool = False,
        form: Optional[Tuple[bytes, str]] = None,
    ) -> Any:
        url = self._base_url + path
        params = {k: str(v) for k, v in (query or {}).items() if v is not None}
        if params:
            url += "?" + urllib.parse.urlencode(params)
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        }
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode("utf-8")
        if form is not None:
            data, headers["Content-Type"] = form
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        if batch_validation:
            headers["X-Batch-Validation"] = batch_validation
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as res:
                content = res.read()
        except urllib.error.HTTPError as err:
            raise error_from_response(err.code, err.headers, err.read()) from None
        if raw:
            return content
        return json.loads(content.decode("utf-8")) if content else None


class Postilon:
    """Client for the Postilon API. Every method returns the parsed JSON response as a ``dict``,
    and raises ``PostilonError`` when the API answers with an error.

    >>> postilon = Postilon(os.environ["POSTILON_API_KEY"])
    >>> postilon.emails.send({"from": "hello@acme.com", "to": "jane@example.com", "subject": "Hi", "text": "Hello"})
    """

    def __init__(self, api_key: str, *, base_url: str = DEFAULT_BASE_URL, timeout: float = 30.0) -> None:
        """``api_key`` is a ``ps_live_…`` or ``ps_test_…`` key. ``timeout`` is in seconds."""
        if not api_key:
            raise ValueError("Postilon: an API key is required (ps_live_… or ps_test_…).")
        transport = _Transport(api_key, base_url, timeout)
        self.emails = Emails(transport)
        self.domains = Domains(transport)
        self.templates = Templates(transport)
        self.files = Files(transport)
        self.suppressions = Suppressions(transport)
        self.webhooks = Webhooks(transport)
        self.inbound = Inbound(transport)
        self.forwarding_rules = ForwardingRules(transport)
        self.streams = Streams(transport)
        self.analytics = Analytics(transport)
        self.contacts = Contacts(transport)
        self.contact_properties = ContactProperties(transport)
        self.segments = Segments(transport)
        self.topics = Topics(transport)
        self.forms = Forms(transport)
        self.marketing = Marketing(transport)
        self.broadcasts = Broadcasts(transport)
        self.automations = Automations(transport)
        self.events = Events(transport)
        self.inboxes = Inboxes(transport)
        self.api_keys = ApiKeys(transport)
        self.credits = Credits(transport)
        self.workspaces = Workspaces(transport)


class _Resource:
    def __init__(self, transport: _Transport) -> None:
        self._t = transport


class Emails(_Resource):
    def send(self, params: SendEmailParams, *, idempotency_key: Optional[str] = None) -> SendEmailResponse:
        """``POST /v1/emails``. ``idempotency_key`` is sent as the ``Idempotency-Key`` header: a retry
        with the same key and body returns the original response instead of sending again."""
        return cast(SendEmailResponse, self._t.request("POST", "/v1/emails", body=params, idempotency_key=idempotency_key))

    def send_batch(
        self,
        params: Union[Sequence[SendEmailParams], SendBatchParams],
        *,
        idempotency_key: Optional[str] = None,
        batch_validation: Optional[Literal["strict", "permissive"]] = None,
    ) -> SendBatchResponse:
        """``POST /v1/emails/batch``: up to 1,000 emails. Either a list of whole emails, each with its own
        ``from``, ``to``, content and ``scheduled_at`` (as Resend's batch send, without ``attachments``),
        or shared content with a ``batch`` of recipients. One email that cannot be sent refuses the whole
        batch; with ``batch_validation="permissive"`` it is left out and listed in the response's
        ``errors`` instead. ``idempotency_key`` covers the whole batch."""
        return cast(
            SendBatchResponse,
            self._t.request(
                "POST", "/v1/emails/batch", body=params, idempotency_key=idempotency_key, batch_validation=batch_validation
            ),
        )

    def get(self, email_id: str) -> Email:
        """``GET /v1/emails/{id}``, with its events."""
        return cast(Email, self._t.request("GET", f"/v1/emails/{_id(email_id)}"))

    def list_events(
        self,
        *,
        after: Optional[str] = None,
        type: Optional[str] = None,
        since: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> EmailEventPage:
        """``GET /v1/emails/events``: the events of all emails, oldest first, for copying them into a
        warehouse. Each call goes on from the last one's ``next_cursor``, passed as ``after``. ``type``
        keeps these types, separated by commas; ``since`` keeps events that happened at this time
        (RFC 3339) or later. An event is listed about a minute after it was recorded."""
        query: Query = {"after": after, "type": type, "since": since, "limit": limit}
        return cast(EmailEventPage, self._t.request("GET", "/v1/emails/events", query=query))

    def list(
        self,
        *,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        status: Optional[str] = None,
        q: Optional[str] = None,
        source: Optional[str] = None,
        stream: Optional[str] = None,
        api_key_id: Optional[str] = None,
        days: Optional[int] = None,
        tag: Optional[str] = None,
        template_id: Optional[str] = None,
        recipient: Optional[str] = None,
        from_: Optional[str] = None,
        to: Optional[str] = None,
        tz: Optional[str] = None,
    ) -> ListPage:
        """``GET /v1/emails``, newest first. ``q`` searches the subject, ID, sender and recipients;
        ``source`` is ``api`` or ``smtp``; ``stream`` keeps emails sent in that stream; ``api_key_id``
        keeps emails sent with that API key; ``days`` keeps emails from the last N days;
        ``tag`` keeps one tag, as ``name:value`` or a name; ``template_id`` one template's emails;
        ``recipient`` emails to that address (the first one in ``to``).
        ``from_`` and ``to`` keep emails created from and up to a day (``YYYY-MM-DD``, both included);
        ``tz`` is their IANA time zone (default UTC)."""
        query: Query = {
            "limit": limit,
            "offset": offset,
            "status": status,
            "q": q,
            "source": source,
            "stream": stream,
            "api_key_id": api_key_id,
            "days": days,
            "tag": tag,
            "template_id": template_id,
            "recipient": recipient,
            "from": from_,
            "to": to,
            "tz": tz,
        }
        return cast(ListPage, self._t.request("GET", "/v1/emails", query=query))

    def update(self, email_id: str, params: UpdateEmailParams) -> Email:
        """``PATCH /v1/emails/{id}``: moves a scheduled email to a new ``scheduled_at`` in the future
        (``400 invalid_scheduled_at`` otherwise), and adds an ``email.rescheduled`` event. Fails with
        ``409 cannot_reschedule`` once it is no longer ``scheduled``."""
        return cast(Email, self._t.request("PATCH", f"/v1/emails/{_id(email_id)}", body=params))

    def cancel(self, email_id: str) -> Email:
        """A queued or scheduled email; fails with ``409 cannot_cancel`` once delivery started."""
        return cast(Email, self._t.request("POST", f"/v1/emails/{_id(email_id)}/cancel"))

    def resend(
        self, email_id: str, *, to: Optional[Union[str, Sequence[str]]] = None, idempotency_key: Optional[str] = None
    ) -> SendEmailResponse:
        """``POST /v1/emails/{id}/resend``: sends an email again, as a new email with the same content, to
        the same people or to those in ``to``. For email sent through the API or SMTP whose content is
        still stored; fails with ``409 cannot_resend`` while it waits to be sent."""
        body: Dict[str, Any] = {} if to is None else {"to": to if isinstance(to, str) else list(to)}
        path = f"/v1/emails/{_id(email_id)}/resend"
        return cast(SendEmailResponse, self._t.request("POST", path, body=body, idempotency_key=idempotency_key))

    def check(self, params: CheckEmailParams) -> EmailCheck:
        """``POST /v1/emails/check``: looks for problems in an email without sending it, and opens its
        links. At most 20 a minute."""
        return cast(EmailCheck, self._t.request("POST", "/v1/emails/check", body=params))

    def validate(self, email: str) -> EmailValidation:
        """``POST /v1/emails/validate``: whether mail to an address is likely to arrive, without
        sending any. 40 credits per address, for workspaces with a paid plan; at most
        10 a second."""
        return cast(EmailValidation, self._t.request("POST", "/v1/emails/validate", body={"email": email}))

    def validate_batch(self, emails: List[str]) -> EmailValidationList:
        """``POST /v1/emails/validate/batch``: ``validate`` for 1 to 100 addresses at once, about 10 a
        second. Credits for all are needed at the start; an address listed twice costs once, and one
        without an answer nothing."""
        return cast(EmailValidationList, self._t.request("POST", "/v1/emails/validate/batch", body={"emails": emails}))

    def share(self, email_id: str) -> SharedEmail:
        """``POST /v1/emails/{id}/share``: a link that shows the email to anyone who has it, for 48 hours.
        It cannot be taken back, so do not share an email with a password reset link or a code in it."""
        return cast(SharedEmail, self._t.request("POST", f"/v1/emails/{_id(email_id)}/share"))

    def export_csv(
        self,
        *,
        status: Optional[str] = None,
        q: Optional[str] = None,
        source: Optional[str] = None,
        stream: Optional[str] = None,
        api_key_id: Optional[str] = None,
        days: Optional[int] = None,
        tag: Optional[str] = None,
        template_id: Optional[str] = None,
        recipient: Optional[str] = None,
        from_: Optional[str] = None,
        to: Optional[str] = None,
        tz: Optional[str] = None,
    ) -> str:
        """``GET /v1/emails/export.csv``: the workspace's emails as CSV text, newest first; all of them,
        or those the filters of ``list`` match."""
        query: Query = {
            "status": status,
            "q": q,
            "source": source,
            "stream": stream,
            "api_key_id": api_key_id,
            "days": days,
            "tag": tag,
            "template_id": template_id,
            "recipient": recipient,
            "from": from_,
            "to": to,
            "tz": tz,
        }
        return cast(bytes, self._t.request("GET", "/v1/emails/export.csv", query=query, raw=True)).decode("utf-8")


class Domains(_Resource):
    def create(self, params: CreateDomainParams) -> Domain:
        return cast(Domain, self._t.request("POST", "/v1/domains", body=params))

    def list(self, *, limit: Optional[int] = None, offset: Optional[int] = None) -> ListPage:
        return cast(ListPage, self._t.request("GET", "/v1/domains", query={"limit": limit, "offset": offset}))

    def get(self, domain_id: str) -> Domain:
        return cast(Domain, self._t.request("GET", f"/v1/domains/{_id(domain_id)}"))

    def verify(self, domain_id: str) -> DomainVerification:
        """Checks the domain's DNS records now."""
        return cast(DomainVerification, self._t.request("POST", f"/v1/domains/{_id(domain_id)}/verify"))

    def get_connect_link(self, domain_id: str) -> DomainConnectLink:
        """A link at which the owner of the domain approves adding its missing DNS records, when its DNS
        is at Cloudflare; ``supported`` is ``False`` otherwise."""
        return cast(DomainConnectLink, self._t.request("GET", f"/v1/domains/{_id(domain_id)}/connect-link"))

    def get_zone_file(self, domain_id: str) -> str:
        """The records DNS does not have yet as a zone file (BIND's format), to import at a DNS provider."""
        return cast(bytes, self._t.request("GET", f"/v1/domains/{_id(domain_id)}/zone-file", raw=True)).decode("utf-8")

    def get_dmarc_report(self, domain_id: str, *, days: Optional[int] = None) -> DmarcReport:
        """``GET /v1/domains/{id}/dmarc``: what mail providers reported about the mail sent in the
        domain's name in the last ``days`` (7, 30 or 90; default 30), by sender, and its DMARC record."""
        return cast(DmarcReport, self._t.request("GET", f"/v1/domains/{_id(domain_id)}/dmarc", query={"days": days}))

    def update(self, domain_id: str, params: UpdateDomainParams) -> Domain:
        """Turns open or click tracking on or off, or inbound email (``inbound_domain``, ``""`` for off)."""
        return cast(Domain, self._t.request("PATCH", f"/v1/domains/{_id(domain_id)}", body=params))

    def delete(self, domain_id: str) -> Deleted:
        return cast(Deleted, self._t.request("DELETE", f"/v1/domains/{_id(domain_id)}"))

    def get_tracking(self, domain_id: str) -> TrackingDomain:
        """The domain's tracking subdomain; ``hostname`` is ``None`` when it has none."""
        return cast(TrackingDomain, self._t.request("GET", f"/v1/domains/{_id(domain_id)}/tracking"))

    def set_tracking(self, domain_id: str, subdomain: str) -> TrackingDomain:
        """``PUT /v1/domains/{id}/tracking``: tracked links use ``subdomain`` (such as ``links``) of the
        verified domain once its CNAME ``record`` is in place."""
        return cast(TrackingDomain, self._t.request("PUT", f"/v1/domains/{_id(domain_id)}/tracking", body={"subdomain": subdomain}))

    def verify_tracking(self, domain_id: str) -> TrackingDomain:
        """Checks the tracking subdomain's CNAME and certificate now."""
        return cast(TrackingDomain, self._t.request("POST", f"/v1/domains/{_id(domain_id)}/tracking/verify"))

    def delete_tracking(self, domain_id: str) -> Deleted:
        """New emails go back to ``track.postilon.com``; links in emails already sent through it stop working."""
        return cast(Deleted, self._t.request("DELETE", f"/v1/domains/{_id(domain_id)}/tracking"))


class Templates(_Resource):
    def create(self, params: CreateTemplateParams) -> Template:
        return cast(Template, self._t.request("POST", "/v1/templates", body=params))

    def list(self, *, folder: Optional[str] = None, limit: Optional[int] = None, offset: Optional[int] = None) -> ListPage:
        """Lists templates; ``folder`` keeps only those in that folder."""
        return cast(ListPage, self._t.request("GET", "/v1/templates", query={"folder": folder, "limit": limit, "offset": offset}))

    def get(self, template_id: str) -> Template:
        return cast(Template, self._t.request("GET", f"/v1/templates/{_id(template_id)}"))

    def update(self, template_id: str, params: UpdateTemplateParams) -> Template:
        """Changes the draft; emails keep using the published version until ``publish``."""
        return cast(Template, self._t.request("PATCH", f"/v1/templates/{_id(template_id)}", body=params))

    def publish(self, template_id: str) -> Template:
        """Publishes the draft: emails sent from then on use it."""
        return cast(Template, self._t.request("POST", f"/v1/templates/{_id(template_id)}/publish"))

    def duplicate(self, template_id: str) -> Template:
        """Copies the draft into a new draft template named "<name> (copy)"."""
        return cast(Template, self._t.request("POST", f"/v1/templates/{_id(template_id)}/duplicate"))

    def list_versions(self, template_id: str, *, limit: Optional[int] = None, offset: Optional[int] = None) -> ListPage:
        """The versions the template was published in, newest first, without their content; the newest
        50 are kept."""
        return cast(
            ListPage,
            self._t.request("GET", f"/v1/templates/{_id(template_id)}/versions", query={"limit": limit, "offset": offset}),
        )

    def get_version(self, template_id: str, version: int) -> TemplateVersion:
        return cast(TemplateVersion, self._t.request("GET", f"/v1/templates/{_id(template_id)}/versions/{int(version)}"))

    def restore_version(self, template_id: str, version: int) -> Template:
        """Copies a version into the draft, replacing it; emails use it once the draft is published."""
        return cast(Template, self._t.request("POST", f"/v1/templates/{_id(template_id)}/versions/{int(version)}/restore"))

    def create_editor_session(self, template_id: str, params: CreateEditorSessionParams) -> EditorSession:
        """Lets one of your own customers edit this template inside your product: show the answer's
        ``url`` in an iframe. Call it from your server, for the person who is signed in there."""
        return cast(EditorSession, self._t.request("POST", f"/v1/templates/{_id(template_id)}/editor-sessions", body=params))

    def delete_editor_session(self, template_id: str, session_id: str) -> Deleted:
        """Ends an editor session at once."""
        return cast(Deleted, self._t.request("DELETE", f"/v1/templates/{_id(template_id)}/editor-sessions/{_id(session_id)}"))

    def delete(self, template_id: str) -> Deleted:
        return cast(Deleted, self._t.request("DELETE", f"/v1/templates/{_id(template_id)}"))


class Files(_Resource):
    def upload(self, params: UploadFileParams) -> FileObject:
        """Uploads an attachment to reuse in many emails as ``{"file_id": …}``."""
        return cast(FileObject, self._t.request("POST", "/v1/files", body=params))

    def list(self, *, limit: Optional[int] = None, offset: Optional[int] = None) -> ListPage:
        return cast(ListPage, self._t.request("GET", "/v1/files", query={"limit": limit, "offset": offset}))

    def delete(self, file_id: str) -> Deleted:
        return cast(Deleted, self._t.request("DELETE", f"/v1/files/{_id(file_id)}"))


class Suppressions(_Resource):
    def list(self, *, q: Optional[str] = None, limit: Optional[int] = None, offset: Optional[int] = None) -> ListPage:
        """``q`` finds the addresses that contain a text."""
        return cast(ListPage, self._t.request("GET", "/v1/suppressions", query={"q": q, "limit": limit, "offset": offset}))

    def create(self, params: CreateSuppressionParams) -> Suppression:
        """``reason`` defaults to ``manual``; without ``stream`` the address is suppressed in every stream."""
        return cast(Suppression, self._t.request("POST", "/v1/suppressions", body=params))

    def import_csv(
        self,
        file: Union[bytes, str],
        *,
        filename: str = "suppressions.csv",
        reason: Optional[Literal["hard_bounce", "complaint", "unsubscribe", "manual"]] = None,
        stream: Optional[str] = None,
    ) -> SuppressionImport:
        """``POST /v1/suppressions/import``: adds the addresses of a CSV, all or nothing. Of its columns,
        ``email`` is needed, and ``reason`` and ``stream`` are read; a file with only addresses, one on
        each line, needs no header row. The arguments ``reason`` (``manual`` by default) and ``stream``
        are for rows that have none. Addresses already on the list stay as they are, and no
        ``suppression.added`` events are sent."""
        fields = {name: value for name, value in (("reason", reason), ("stream", stream)) if value is not None}
        content = file.encode("utf-8") if isinstance(file, str) else file
        form = _multipart(fields, filename, content)
        return cast(SuppressionImport, self._t.request("POST", "/v1/suppressions/import", form=form))

    def export_csv(self) -> str:
        """``GET /v1/suppressions/export.csv``: every suppression as CSV text, oldest first, with the columns
        an import reads."""
        return cast(bytes, self._t.request("GET", "/v1/suppressions/export.csv", raw=True)).decode("utf-8")

    def delete(self, suppression_id: str) -> Deleted:
        """Removes a suppression (``sup_…``), so the address can be sent to again."""
        return cast(Deleted, self._t.request("DELETE", f"/v1/suppressions/{_id(suppression_id)}"))


class Webhooks(_Resource):
    def create(self, params: CreateWebhookParams) -> Webhook:
        """The response's ``signing_secret`` is the key for ``verify_signature``."""
        return cast(Webhook, self._t.request("POST", "/v1/webhooks", body=params))

    def list(self, *, limit: Optional[int] = None, offset: Optional[int] = None) -> ListPage:
        return cast(ListPage, self._t.request("GET", "/v1/webhooks", query={"limit": limit, "offset": offset}))

    def get(self, webhook_id: str) -> Webhook:
        return cast(Webhook, self._t.request("GET", f"/v1/webhooks/{_id(webhook_id)}"))

    def update(self, webhook_id: str, params: UpdateWebhookParams) -> Webhook:
        return cast(Webhook, self._t.request("PATCH", f"/v1/webhooks/{_id(webhook_id)}", body=params))

    def delete(self, webhook_id: str) -> Deleted:
        return cast(Deleted, self._t.request("DELETE", f"/v1/webhooks/{_id(webhook_id)}"))

    def rotate_secret(self, webhook_id: str, *, keep_old_hours: Optional[int] = None) -> Webhook:
        """Gives the endpoint a new ``signing_secret``. The old one signs too for ``keep_old_hours`` (0 to 24,
        24 by default), so you can put the new one in place without refusing a request."""
        body = {} if keep_old_hours is None else {"keep_old_hours": keep_old_hours}
        return cast(Webhook, self._t.request("POST", f"/v1/webhooks/{_id(webhook_id)}/rotate-secret", body=body))

    def test(self, webhook_id: str) -> WebhookDelivery:
        """Sends a ``webhook.test`` event to the endpoint."""
        return cast(WebhookDelivery, self._t.request("POST", f"/v1/webhooks/{_id(webhook_id)}/test"))

    def list_event_types(self) -> Dict[str, List[str]]:
        """``GET /v1/webhooks/events``: the event types an endpoint can subscribe to."""
        return cast(Dict[str, List[str]], self._t.request("GET", "/v1/webhooks/events"))

    def list_deliveries(
        self,
        *,
        webhook_id: Optional[str] = None,
        status: Optional[Literal["pending", "delivered", "failed"]] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> ListPage:
        """Recent deliveries, optionally of one endpoint (``webhook_id``) or with one ``status``."""
        query: Query = {"webhook_id": webhook_id, "status": status, "limit": limit, "offset": offset}
        return cast(ListPage, self._t.request("GET", "/v1/webhooks/deliveries", query=query))

    def replay_failed(self, webhook_id: str) -> Dict[str, int]:
        """Queues the endpoint's failed deliveries again, the oldest first and at most 10,000 in one call;
        ``queued`` in the answer says how many. Test events stay failed."""
        return cast(Dict[str, int], self._t.request("POST", f"/v1/webhooks/{_id(webhook_id)}/replay-failed"))

    def replay_delivery(self, delivery_id: str) -> WebhookDelivery:
        """Sends a delivery again, as a new delivery."""
        return cast(WebhookDelivery, self._t.request("POST", f"/v1/webhooks/deliveries/{_id(delivery_id)}/replay"))

    @staticmethod
    def verify_signature(
        raw_body: Union[str, bytes], header: Optional[str], secret: str, *, tolerance_seconds: int = 300
    ) -> bool:
        """Same as ``postilon.verify_webhook_signature``."""
        return verify_webhook_signature(raw_body, header, secret, tolerance_seconds=tolerance_seconds)


class Inbound(_Resource):
    """Email received on an inbound domain (https://postilon.com/docs/inbound)."""

    def list(self, *, q: Optional[str] = None, limit: Optional[int] = None, offset: Optional[int] = None) -> ListPage:
        """``GET /v1/inbound``, newest first; ``q`` searches the subject, sender and recipient."""
        return cast(ListPage, self._t.request("GET", "/v1/inbound", query={"q": q, "limit": limit, "offset": offset}))

    def get(self, inbound_id: str) -> InboundEmail:
        """``GET /v1/inbound/{id}``, with its headers."""
        return cast(InboundEmail, self._t.request("GET", f"/v1/inbound/{_id(inbound_id)}"))

    def attachment(self, inbound_id: str, index: int) -> bytes:
        """Attachment ``index`` (from 0, as in ``attachments``), as bytes."""
        return cast(bytes, self._t.request("GET", f"/v1/inbound/{_id(inbound_id)}/attachments/{int(index)}", raw=True))

    def raw(self, inbound_id: str) -> bytes:
        """The message as received (RFC 5322), as bytes for ``email.message_from_bytes``."""
        return cast(bytes, self._t.request("GET", f"/v1/inbound/{_id(inbound_id)}/raw", raw=True))

    def forward(self, inbound_id: str, params: ForwardInboundParams, *, idempotency_key: Optional[str] = None) -> SendEmailResponse:
        """Sends the email on to other addresses, with its attachments; answers go to its sender.
        Needs a live key; each recipient counts as one email."""
        path = f"/v1/inbound/{_id(inbound_id)}/forward"
        return cast(SendEmailResponse, self._t.request("POST", path, body=params, idempotency_key=idempotency_key))


class ForwardingRules(_Resource):
    """Rules that forward received email (https://postilon.com/docs/inbound#forwarding). Changing
    them needs a live key."""

    def create(self, params: CreateForwardingRuleParams) -> ForwardingRule:
        return cast(ForwardingRule, self._t.request("POST", "/v1/forwarding-rules", body=params))

    def list(self) -> ListPage:
        return cast(ListPage, self._t.request("GET", "/v1/forwarding-rules"))

    def get(self, rule_id: str) -> ForwardingRule:
        return cast(ForwardingRule, self._t.request("GET", f"/v1/forwarding-rules/{_id(rule_id)}"))

    def update(self, rule_id: str, params: UpdateForwardingRuleParams) -> ForwardingRule:
        return cast(ForwardingRule, self._t.request("PATCH", f"/v1/forwarding-rules/{_id(rule_id)}", body=params))

    def delete(self, rule_id: str) -> Deleted:
        return cast(Deleted, self._t.request("DELETE", f"/v1/forwarding-rules/{_id(rule_id)}"))


class Streams(_Resource):
    """Sending streams keep kinds of email apart, each with its own suppressions. ``transactional``
    is the default stream and cannot be changed or deleted."""

    def list(self) -> ListPage:
        """Every stream, in one list."""
        return cast(ListPage, self._t.request("GET", "/v1/streams"))

    def create(self, params: CreateStreamParams) -> Stream:
        return cast(Stream, self._t.request("POST", "/v1/streams", body=params))

    def get(self, name: str) -> Stream:
        return cast(Stream, self._t.request("GET", f"/v1/streams/{_id(name)}"))

    def update(self, name: str, params: UpdateStreamParams) -> Stream:
        return cast(Stream, self._t.request("PATCH", f"/v1/streams/{_id(name)}", body=params))

    def delete(self, name: str) -> Deleted:
        """Fails with ``409 stream_in_use`` while an active API key sends in the stream."""
        return cast(Deleted, self._t.request("DELETE", f"/v1/streams/{_id(name)}"))



class Analytics(_Resource):
    def get(
        self,
        *,
        days: Optional[int] = None,
        from_: Optional[str] = None,
        to: Optional[str] = None,
        tz: Optional[str] = None,
        status: Optional[str] = None,
        source: Optional[str] = None,
        stream: Optional[str] = None,
        domain: Optional[str] = None,
        tag: Optional[str] = None,
        template_id: Optional[str] = None,
    ) -> AnalyticsResult:
        """``GET /v1/analytics``: the workspace's emails per day. The range is the last ``days`` (default
        30, at most 366), or ``from_`` to ``to`` (``YYYY-MM-DD``); ``tz`` is an IANA time zone (default
        UTC); ``domain`` keeps one sender domain, such as ``acme.com``; ``tag`` one tag, as
        ``name:value`` or a name; ``template_id`` the emails sent with one template."""
        query: Query = {
            "days": days,
            "from": from_,
            "to": to,
            "tz": tz,
            "status": status,
            "source": source,
            "stream": stream,
            "domain": domain,
            "tag": tag,
            "template_id": template_id,
        }
        return cast(AnalyticsResult, self._t.request("GET", "/v1/analytics", query=query))


class Contacts(_Resource):
    """The Audience's contacts (https://postilon.com/docs/audience). A contact is named by its ID
    (``con_…``) or its email address."""

    def create(self, params: CreateContactParams) -> Contact:
        return cast(Contact, self._t.request("POST", "/v1/contacts", body=params))

    def list(
        self,
        *,
        q: Optional[str] = None,
        segment_id: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> ListPage:
        """Newest first; ``q`` searches the address and names, ``segment_id`` keeps one segment's contacts."""
        query: Query = {"q": q, "segment_id": segment_id, "limit": limit, "offset": offset}
        return cast(ListPage, self._t.request("GET", "/v1/contacts", query=query))

    def export_csv(self) -> str:
        """``GET /v1/contacts/export.csv``: every contact as CSV text, oldest first, with one column per property."""
        return cast(bytes, self._t.request("GET", "/v1/contacts/export.csv", raw=True)).decode("utf-8")

    def get(self, contact: str) -> Contact:
        return cast(Contact, self._t.request("GET", f"/v1/contacts/{_id(contact)}"))

    def update(self, contact: str, params: UpdateContactParams) -> Contact:
        """Changes only the fields named; ``properties`` are merged, and a ``None`` value removes one."""
        return cast(Contact, self._t.request("PATCH", f"/v1/contacts/{_id(contact)}", body=params))

    def delete(self, contact: str) -> Deleted:
        return cast(Deleted, self._t.request("DELETE", f"/v1/contacts/{_id(contact)}"))

    def list_segments(self, contact: str) -> ListPage:
        """The segments the contact is in."""
        return cast(ListPage, self._t.request("GET", f"/v1/contacts/{_id(contact)}/segments"))

    def add_to_segment(self, contact: str, segment_id: str) -> SegmentMembership:
        return cast(SegmentMembership, self._t.request("POST", f"/v1/contacts/{_id(contact)}/segments/{_id(segment_id)}"))

    def remove_from_segment(self, contact: str, segment_id: str) -> SegmentMembership:
        return cast(SegmentMembership, self._t.request("DELETE", f"/v1/contacts/{_id(contact)}/segments/{_id(segment_id)}"))

    def list_topics(self, contact: str) -> ListPage:
        """The contact's subscription to every topic (``ContactTopic``)."""
        return cast(ListPage, self._t.request("GET", f"/v1/contacts/{_id(contact)}/topics"))

    def update_topics(self, contact: str, topics: List[TopicChoice]) -> ListPage:
        """Sets the contact's choice for the topics given, and returns its subscription to every topic."""
        return cast(ListPage, self._t.request("PATCH", f"/v1/contacts/{_id(contact)}/topics", body={"topics": topics}))

    def list_consents(self, contact: str, *, limit: Optional[int] = None, offset: Optional[int] = None) -> ListPage:
        """The changes of the contact's subscriptions (``ContactConsent``), newest first."""
        return cast(ListPage, self._t.request("GET", f"/v1/contacts/{_id(contact)}/consents", query={"limit": limit, "offset": offset}))

    def import_csv(
        self,
        file: Union[bytes, str],
        *,
        filename: str = "contacts.csv",
        column_map: Optional[Dict[str, Any]] = None,
        on_conflict: Optional[Literal["upsert", "skip"]] = None,
        segments: Optional[List[SegmentRef]] = None,
        topics: Optional[List[TopicChoice]] = None,
    ) -> ContactImport:
        """``POST /v1/contacts/imports``: imports a CSV with a header row, all or nothing. Without
        ``column_map`` (such as ``{"email": "Email", "properties": {"plan": "Plan"}}``), columns named
        ``email``, ``first_name``, ``last_name``, ``unsubscribed`` or a property key are used.
        ``on_conflict`` is ``upsert`` (the default) or ``skip``; ``segments`` and ``topics`` apply to
        every imported contact."""
        fields: Dict[str, str] = {}
        if column_map is not None:
            fields["column_map"] = json.dumps(column_map)
        if on_conflict is not None:
            fields["on_conflict"] = on_conflict
        if segments is not None:
            fields["segments"] = json.dumps(segments)
        if topics is not None:
            fields["topics"] = json.dumps(topics)
        content = file.encode("utf-8") if isinstance(file, str) else file
        form = _multipart(fields, filename, content)
        return cast(ContactImport, self._t.request("POST", "/v1/contacts/imports", form=form))

    def list_imports(self) -> ListPage:
        """Recent imports."""
        return cast(ListPage, self._t.request("GET", "/v1/contacts/imports"))

    def get_import(self, import_id: str) -> ContactImport:
        return cast(ContactImport, self._t.request("GET", f"/v1/contacts/imports/{_id(import_id)}"))


class ContactProperties(_Resource):
    """Your own contact fields. Define a property before contacts carry it."""

    def create(self, params: CreateContactPropertyParams) -> ContactProperty:
        return cast(ContactProperty, self._t.request("POST", "/v1/contact-properties", body=params))

    def list(self) -> ListPage:
        return cast(ListPage, self._t.request("GET", "/v1/contact-properties"))

    def get(self, property_id: str) -> ContactProperty:
        return cast(ContactProperty, self._t.request("GET", f"/v1/contact-properties/{_id(property_id)}"))

    def update(self, property_id: str, params: UpdateContactPropertyParams) -> ContactProperty:
        """Changes the fallback value; the key and type cannot change."""
        return cast(ContactProperty, self._t.request("PATCH", f"/v1/contact-properties/{_id(property_id)}", body=params))

    def delete(self, property_id: str) -> Deleted:
        """Deletes the property and every contact's value for it."""
        return cast(Deleted, self._t.request("DELETE", f"/v1/contact-properties/{_id(property_id)}"))


class Segments(_Resource):
    """Groups of contacts that broadcasts go to. Deleting a segment keeps its contacts."""

    def create(self, params: SegmentParams) -> Segment:
        return cast(Segment, self._t.request("POST", "/v1/segments", body=params))

    def list(self) -> ListPage:
        """Every segment, with its ``contact_count``."""
        return cast(ListPage, self._t.request("GET", "/v1/segments"))

    def get(self, segment_id: str) -> Segment:
        return cast(Segment, self._t.request("GET", f"/v1/segments/{_id(segment_id)}"))

    def preview(self, conditions: Dict[str, Any]) -> Dict[str, int]:
        """``contact_count``: how many contacts meet ``conditions`` now, without creating a segment."""
        return cast(Dict[str, int], self._t.request("POST", "/v1/segments/preview", body={"conditions": conditions}))

    def update(self, segment_id: str, params: UpdateSegmentParams) -> Segment:
        """Renames the segment, or replaces a dynamic segment's conditions."""
        return cast(Segment, self._t.request("PATCH", f"/v1/segments/{_id(segment_id)}", body=params))

    def delete(self, segment_id: str) -> Deleted:
        return cast(Deleted, self._t.request("DELETE", f"/v1/segments/{_id(segment_id)}"))

    def list_contacts(
        self, segment_id: str, *, q: Optional[str] = None, limit: Optional[int] = None, offset: Optional[int] = None
    ) -> ListPage:
        """The segment's contacts, newest first."""
        query: Query = {"q": q, "limit": limit, "offset": offset}
        return cast(ListPage, self._t.request("GET", f"/v1/segments/{_id(segment_id)}/contacts", query=query))


class Topics(_Resource):
    """Kinds of email contacts subscribe to or leave, such as "Product news"."""

    def create(self, params: CreateTopicParams) -> Topic:
        return cast(Topic, self._t.request("POST", "/v1/topics", body=params))

    def list(self) -> ListPage:
        return cast(ListPage, self._t.request("GET", "/v1/topics"))

    def get(self, topic_id: str) -> Topic:
        return cast(Topic, self._t.request("GET", f"/v1/topics/{_id(topic_id)}"))

    def update(self, topic_id: str, params: UpdateTopicParams) -> Topic:
        """``default_subscription`` cannot change."""
        return cast(Topic, self._t.request("PATCH", f"/v1/topics/{_id(topic_id)}", body=params))

    def delete(self, topic_id: str) -> Deleted:
        return cast(Deleted, self._t.request("DELETE", f"/v1/topics/{_id(topic_id)}"))


class Forms(_Resource):
    """Signup forms that add people to the Audience (https://postilon.com/docs/forms)."""

    def create(self, params: CreateFormParams) -> Form:
        return cast(Form, self._t.request("POST", "/v1/forms", body=params))

    def list(self) -> ListPage:
        return cast(ListPage, self._t.request("GET", "/v1/forms"))

    def get(self, form_id: str) -> Form:
        return cast(Form, self._t.request("GET", f"/v1/forms/{_id(form_id)}"))

    def update(self, form_id: str, params: UpdateFormParams) -> Form:
        return cast(Form, self._t.request("PATCH", f"/v1/forms/{_id(form_id)}", body=params))

    def delete(self, form_id: str) -> Deleted:
        """Deletes the form and its signups; the contacts stay."""
        return cast(Deleted, self._t.request("DELETE", f"/v1/forms/{_id(form_id)}"))

    def list_submissions(
        self, form_id: str, *, status: Optional[Literal["pending", "confirmed"]] = None, limit: Optional[int] = None, offset: Optional[int] = None
    ) -> ListPage:
        """Who signed up, newest first: one entry per email address."""
        query: Query = {"status": status, "limit": limit, "offset": offset}
        return cast(ListPage, self._t.request("GET", f"/v1/forms/{_id(form_id)}/submissions", query=query))


class Marketing(_Resource):
    def usage(self) -> MarketingUsage:
        """``GET /v1/marketing/usage``: contacts, segments and broadcast emails this month against the plan."""
        return cast(MarketingUsage, self._t.request("GET", "/v1/marketing/usage"))

    def get_settings(self) -> MarketingSettings:
        return cast(MarketingSettings, self._t.request("GET", "/v1/marketing/settings"))

    def update_settings(self, params: UpdateMarketingSettingsParams) -> MarketingSettings:
        """``PUT /v1/marketing/settings``: the postal address every broadcast shows, and how many marketing
        emails a contact gets."""
        return cast(MarketingSettings, self._t.request("PUT", "/v1/marketing/settings", body=params))


class Broadcasts(_Resource):
    """Marketing email to a segment of contacts (https://postilon.com/docs/broadcasts)."""

    def create(self, params: CreateBroadcastParams) -> Broadcast:
        """Saves a draft; with ``"send": True`` (and optionally ``scheduled_at``) sends or schedules it too."""
        return cast(Broadcast, self._t.request("POST", "/v1/broadcasts", body=params))

    def list(self, *, limit: Optional[int] = None, offset: Optional[int] = None) -> ListPage:
        """Newest first, without content."""
        return cast(ListPage, self._t.request("GET", "/v1/broadcasts", query={"limit": limit, "offset": offset}))

    def get(self, broadcast_id: str) -> Broadcast:
        """With ``stats`` once sent."""
        return cast(Broadcast, self._t.request("GET", f"/v1/broadcasts/{_id(broadcast_id)}"))

    def update(self, broadcast_id: str, params: UpdateBroadcastParams) -> Broadcast:
        """A draft or scheduled broadcast; fails with ``409 broadcast_not_editable`` once sent or canceled."""
        return cast(Broadcast, self._t.request("PATCH", f"/v1/broadcasts/{_id(broadcast_id)}", body=params))

    def delete(self, broadcast_id: str) -> Deleted:
        """A draft, scheduled or canceled broadcast."""
        return cast(Deleted, self._t.request("DELETE", f"/v1/broadcasts/{_id(broadcast_id)}"))

    def send(self, broadcast_id: str, *, scheduled_at: Optional[str] = None) -> Broadcast:
        """Sends now, or at ``scheduled_at`` (RFC 3339 or a phrase such as ``in 1 hour``, at most 30 days ahead)."""
        body = {"scheduled_at": scheduled_at} if scheduled_at is not None else None
        return cast(Broadcast, self._t.request("POST", f"/v1/broadcasts/{_id(broadcast_id)}/send", body=body))

    def cancel(self, broadcast_id: str) -> BroadcastCancelResult:
        """Stops a scheduled broadcast, or a sent one's emails still waiting to go out."""
        return cast(BroadcastCancelResult, self._t.request("POST", f"/v1/broadcasts/{_id(broadcast_id)}/cancel"))

    def choose_winner(self, broadcast_id: str, winner: Literal["a", "b"]) -> Broadcast:
        """Ends an A/B test early: the version goes to the rest of the segment now."""
        return cast(Broadcast, self._t.request("POST", f"/v1/broadcasts/{_id(broadcast_id)}/winner", body={"winner": winner}))

    def duplicate(self, broadcast_id: str) -> Broadcast:
        """Copies the broadcast into a new draft."""
        return cast(Broadcast, self._t.request("POST", f"/v1/broadcasts/{_id(broadcast_id)}/duplicate"))

    def test(self, broadcast_id: str, to: List[str]) -> BroadcastTestResult:
        """Sends the broadcast as it stands to 1 to 5 addresses, with ``[Test]`` before the subject."""
        return cast(BroadcastTestResult, self._t.request("POST", f"/v1/broadcasts/{_id(broadcast_id)}/test", body={"to": to}))

    def list_recipients(
        self, broadcast_id: str, *, status: Optional[str] = None, limit: Optional[int] = None, offset: Optional[int] = None
    ) -> ListPage:
        """The broadcast's emails (``BroadcastRecipient``) and their status."""
        query: Query = {"status": status, "limit": limit, "offset": offset}
        return cast(ListPage, self._t.request("GET", f"/v1/broadcasts/{_id(broadcast_id)}/recipients", query=query))

    def export_recipients_csv(self, broadcast_id: str) -> str:
        """``GET /v1/broadcasts/{id}/recipients/export.csv``: every email of the broadcast as CSV text, with
        when it was delivered, first opened and first clicked."""
        path = f"/v1/broadcasts/{_id(broadcast_id)}/recipients/export.csv"
        return cast(bytes, self._t.request("GET", path, raw=True)).decode("utf-8")


class Automations(_Resource):
    """Marketing email sent when something happens to a contact (https://postilon.com/docs/automations)."""

    def create(self, params: CreateAutomationParams) -> Automation:
        """Saves a draft; with ``"status": "active"`` activates it too."""
        return cast(Automation, self._t.request("POST", "/v1/automations", body=params))

    def list(
        self, *, status: Optional[str] = None, limit: Optional[int] = None, offset: Optional[int] = None
    ) -> ListPage:
        """Newest first, without step content."""
        query: Query = {"status": status, "limit": limit, "offset": offset}
        return cast(ListPage, self._t.request("GET", "/v1/automations", query=query))

    def get(self, automation_id: str) -> Automation:
        """With ``stats`` of its runs and emails."""
        return cast(Automation, self._t.request("GET", f"/v1/automations/{_id(automation_id)}"))

    def update(self, automation_id: str, params: UpdateAutomationParams) -> Automation:
        """A draft or paused automation; an active one can change only its ``name``."""
        return cast(Automation, self._t.request("PATCH", f"/v1/automations/{_id(automation_id)}", body=params))

    def delete(self, automation_id: str) -> Deleted:
        """Deletes the automation and its runs."""
        return cast(Deleted, self._t.request("DELETE", f"/v1/automations/{_id(automation_id)}"))

    def duplicate(self, automation_id: str) -> Automation:
        """Copies the automation, without its runs, into a new draft named "<name> (copy)"."""
        return cast(Automation, self._t.request("POST", f"/v1/automations/{_id(automation_id)}/duplicate"))

    def activate(self, automation_id: str) -> Automation:
        """Checks the automation and turns it on."""
        return cast(Automation, self._t.request("POST", f"/v1/automations/{_id(automation_id)}/activate"))

    def pause(self, automation_id: str) -> Automation:
        """Stops new runs; runs in progress wait at their step."""
        return cast(Automation, self._t.request("POST", f"/v1/automations/{_id(automation_id)}/pause"))

    def test_step(
        self, automation_id: str, step_key: str, to: List[str], *, payload: Optional[Dict[str, Any]] = None
    ) -> BroadcastTestResult:
        """Sends a ``send_email`` step, in any branch, as it stands to 1 to 5 addresses, with ``[Test]``
        before the subject; ``payload`` is a sample event for the ``{{ event.<field> }}`` placeholders."""
        body: Dict[str, Any] = {"to": to}
        if payload is not None:
            body["payload"] = payload
        path = f"/v1/automations/{_id(automation_id)}/steps/{_id(step_key)}/test"
        return cast(BroadcastTestResult, self._t.request("POST", path, body=body))

    def list_runs(
        self,
        automation_id: str,
        *,
        status: Optional[Sequence[RunStatus]] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> ListPage:
        """Its runs (``AutomationRun``), newest first; ``status`` keeps runs with any of these statuses."""
        query: Query = {"status": _csv(status), "limit": limit, "offset": offset}
        return cast(ListPage, self._t.request("GET", f"/v1/automations/{_id(automation_id)}/runs", query=query))

    def get_run(self, automation_id: str, run_id: str) -> AutomationRun:
        """One run, with the steps it went through."""
        return cast(AutomationRun, self._t.request("GET", f"/v1/automations/{_id(automation_id)}/runs/{_id(run_id)}"))

    def cancel_run(self, automation_id: str, run_id: str) -> AutomationRun:
        """A ``running`` or ``quota_exceeded`` run."""
        path = f"/v1/automations/{_id(automation_id)}/runs/{_id(run_id)}/cancel"
        return cast(AutomationRun, self._t.request("POST", path))

    def retry_run(self, automation_id: str, run_id: str) -> AutomationRun:
        """Retries a run without sending the event again; the automation must be active. A ``failed`` run
        is retried once, within 30 days, if it sent no email, as a new run from the trigger (``retry_of``);
        a ``quota_exceeded`` run goes on at once (``402 card_required``, or ``429 marketing_limit_reached``
        while what held it is there). Returns the run that goes on. It can send real email."""
        path = f"/v1/automations/{_id(automation_id)}/runs/{_id(run_id)}/retry"
        return cast(AutomationRun, self._t.request("POST", path))


class Events(_Resource):
    """Custom events that start automations. An event is named by its ID or its name."""

    def send(self, params: SendEventParams, *, idempotency_key: Optional[str] = None) -> SendEventResponse:
        """``POST /v1/events/send``: every active automation on the event starts a run for the contact.
        For 24 hours, a retry with the same ``idempotency_key`` for the same event and contact starts nothing more."""
        return cast(SendEventResponse, self._t.request("POST", "/v1/events/send", body=params, idempotency_key=idempotency_key))

    def create(self, params: CreateEventParams) -> CustomEvent:
        return cast(CustomEvent, self._t.request("POST", "/v1/events", body=params))

    def list(self) -> ListPage:
        """Every event, with ``received_30d`` and ``last_received_at``."""
        return cast(ListPage, self._t.request("GET", "/v1/events"))

    def get(self, event: str) -> CustomEvent:
        return cast(CustomEvent, self._t.request("GET", f"/v1/events/{_id(event)}"))

    def update(self, event: str, params: UpdateEventParams) -> CustomEvent:
        """Replaces the event's ``schema``."""
        return cast(CustomEvent, self._t.request("PATCH", f"/v1/events/{_id(event)}", body=params))

    def delete(self, event: str) -> Deleted:
        return cast(Deleted, self._t.request("DELETE", f"/v1/events/{_id(event)}"))


class Inboxes(_Resource):
    """Addresses whose mail is kept in threads to read, label and answer
    (https://postilon.com/docs/inboxes). An inbox is named by its ID (``ibx_…``) or its address."""

    def create(self, params: CreateInboxParams) -> Inbox:
        return cast(Inbox, self._t.request("POST", "/v1/inboxes", body=params))

    def list(self) -> ListPage:
        return cast(ListPage, self._t.request("GET", "/v1/inboxes"))

    def get(self, inbox: str) -> Inbox:
        return cast(Inbox, self._t.request("GET", f"/v1/inboxes/{_id(inbox)}"))

    def update(self, inbox: str, params: UpdateInboxParams) -> Inbox:
        return cast(Inbox, self._t.request("PATCH", f"/v1/inboxes/{_id(inbox)}", body=params))

    def delete(self, inbox: str) -> InboxDeleted:
        """Deletes the inbox with its threads and labels; its messages stay under Emails."""
        return cast(InboxDeleted, self._t.request("DELETE", f"/v1/inboxes/{_id(inbox)}"))

    def send(self, inbox: str, params: InboxEmailParams, *, idempotency_key: Optional[str] = None) -> InboxEmailResponse:
        """``POST /v1/inboxes/{inbox}/emails``: a new email from the inbox, starting a thread. Needs a
        live key; each recipient counts as one email."""
        path = f"/v1/inboxes/{_id(inbox)}/emails"
        return cast(InboxEmailResponse, self._t.request("POST", path, body=params, idempotency_key=idempotency_key))

    def list_threads(
        self,
        inbox: str,
        *,
        folders: Optional[Sequence[Folder]] = None,
        labels: Optional[Sequence[str]] = None,
        read: Optional[bool] = None,
        assignee: Optional[str] = None,
        q: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> ListPage:
        """Threads (``InboxThread``), most recently active first: in ``folders`` (default ``inbox``),
        with any of ``labels`` (label IDs), read or unread, assigned to ``assignee`` (a member's email
        address, or ``"none"``)."""
        query: Query = {
            "folders": _csv(folders),
            "labels": _csv(labels),
            "read": _bool(read),
            "assignee": assignee,
            "q": q,
            "limit": limit,
            "offset": offset,
        }
        return cast(ListPage, self._t.request("GET", f"/v1/inboxes/{_id(inbox)}/threads", query=query))

    def search_threads(
        self,
        inbox: str,
        query: str,
        *,
        folders: Optional[Sequence[Folder]] = None,
        labels: Optional[Sequence[str]] = None,
        read: Optional[bool] = None,
        assignee: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> ListPage:
        """Threads whose subject, addresses or text match ``query``, with the filters of ``list_threads``."""
        params: Query = {
            "query": query,
            "folders": _csv(folders),
            "labels": _csv(labels),
            "read": _bool(read),
            "assignee": assignee,
            "limit": limit,
            "offset": offset,
        }
        return cast(ListPage, self._t.request("GET", f"/v1/inboxes/{_id(inbox)}/threads/search", query=params))

    def get_thread(self, inbox: str, thread_id: str) -> InboxThread:
        return cast(InboxThread, self._t.request("GET", f"/v1/inboxes/{_id(inbox)}/threads/{_id(thread_id)}"))

    def update_thread(self, inbox: str, thread_id: str, params: UpdateThreadParams) -> InboxThread:
        """Marks the thread read or unread, moves it to another ``folder``, or assigns it to a member."""
        path = f"/v1/inboxes/{_id(inbox)}/threads/{_id(thread_id)}"
        return cast(InboxThread, self._t.request("PATCH", path, body=params))

    def delete_thread(self, inbox: str, thread_id: str) -> InboxDeleted:
        """Moves the thread to the trash, where it is deleted after 30 days."""
        return cast(InboxDeleted, self._t.request("DELETE", f"/v1/inboxes/{_id(inbox)}/threads/{_id(thread_id)}"))

    def list_thread_emails(self, inbox: str, thread_id: str) -> ListPage:
        """The thread's messages (``InboxMessage``), oldest first, with their content."""
        return cast(ListPage, self._t.request("GET", f"/v1/inboxes/{_id(inbox)}/threads/{_id(thread_id)}/emails"))

    def get_thread_email(self, inbox: str, thread_id: str, email_id: str) -> InboxMessage:
        path = f"/v1/inboxes/{_id(inbox)}/threads/{_id(thread_id)}/emails/{_id(email_id)}"
        return cast(InboxMessage, self._t.request("GET", path))

    def reply(
        self, inbox: str, thread_id: str, email_id: str, params: ReplyParams, *, idempotency_key: Optional[str] = None
    ) -> InboxEmailResponse:
        """Answers a message in the thread, from the inbox's address. Needs a live key; each recipient counts as one email."""
        path = f"/v1/inboxes/{_id(inbox)}/threads/{_id(thread_id)}/emails/{_id(email_id)}/reply"
        return cast(InboxEmailResponse, self._t.request("POST", path, body=params, idempotency_key=idempotency_key))

    def forward(
        self, inbox: str, thread_id: str, email_id: str, params: ForwardParams, *, idempotency_key: Optional[str] = None
    ) -> InboxEmailResponse:
        """Sends a message of the thread on, under a note, with its attachments. Needs a live key; one
        credit per recipient."""
        path = f"/v1/inboxes/{_id(inbox)}/threads/{_id(thread_id)}/emails/{_id(email_id)}/forward"
        return cast(InboxEmailResponse, self._t.request("POST", path, body=params, idempotency_key=idempotency_key))

    def create_draft(self, inbox: str, params: CreateDraftParams) -> InboxDraft:
        """Saves an email or a reply to send later. A message has one draft at a time: asking for a second
        returns the first, unchanged."""
        return cast(InboxDraft, self._t.request("POST", f"/v1/inboxes/{_id(inbox)}/drafts", body=params))

    def list_drafts(
        self, inbox: str, *, thread_id: Optional[str] = None, limit: Optional[int] = None, offset: Optional[int] = None
    ) -> ListPage:
        """Drafts (``InboxDraft``), last changed first; with ``thread_id``, only the replies in that thread."""
        query: Query = {"thread_id": thread_id, "limit": limit, "offset": offset}
        return cast(ListPage, self._t.request("GET", f"/v1/inboxes/{_id(inbox)}/drafts", query=query))

    def get_draft(self, inbox: str, draft_id: str) -> InboxDraft:
        return cast(InboxDraft, self._t.request("GET", f"/v1/inboxes/{_id(inbox)}/drafts/{_id(draft_id)}"))

    def update_draft(self, inbox: str, draft_id: str, params: UpdateDraftParams) -> InboxDraft:
        """Changes the fields given; ``html`` or ``text`` replaces both."""
        return cast(InboxDraft, self._t.request("PATCH", f"/v1/inboxes/{_id(inbox)}/drafts/{_id(draft_id)}", body=params))

    def delete_draft(self, inbox: str, draft_id: str) -> InboxDeleted:
        """Discards the draft."""
        return cast(InboxDeleted, self._t.request("DELETE", f"/v1/inboxes/{_id(inbox)}/drafts/{_id(draft_id)}"))

    def send_draft(self, inbox: str, draft_id: str, *, expected_updated_at: Optional[str] = None) -> InboxEmailResponse:
        """Sends the draft, which is then gone. Needs a live key; each recipient counts as one email. A draft is
        sent once: sending it again returns the same email. With ``expected_updated_at``, its ``updated_at`` as you
        last read it, a draft that was changed after that is not sent (``409 draft_changed``)."""
        path = f"/v1/inboxes/{_id(inbox)}/drafts/{_id(draft_id)}/send"
        body = {"expected_updated_at": expected_updated_at} if expected_updated_at else None
        return cast(InboxEmailResponse, self._t.request("POST", path, body=body))

    def add_draft_attachment(
        self, inbox: str, draft_id: str, filename: str, content: bytes, *, content_type: Optional[str] = None, content_id: Optional[str] = None
    ) -> InboxDraft:
        """Attaches a file, up to 20 to a draft, and returns the draft. ``content_id`` makes it an inline image
        that the draft's ``html`` shows as ``cid:<content_id>``."""
        body = {"filename": filename, "content": base64.b64encode(content).decode("ascii")}
        if content_type:
            body["content_type"] = content_type
        if content_id:
            body["content_id"] = content_id
        return cast(InboxDraft, self._t.request("POST", f"/v1/inboxes/{_id(inbox)}/drafts/{_id(draft_id)}/attachments", body=body))

    def delete_draft_attachment(self, inbox: str, draft_id: str, attachment_id: str) -> InboxDraft:
        """Removes a file (``att_…``) from the draft and returns the draft."""
        path = f"/v1/inboxes/{_id(inbox)}/drafts/{_id(draft_id)}/attachments/{_id(attachment_id)}"
        return cast(InboxDraft, self._t.request("DELETE", path))

    def add_thread_labels(self, inbox: str, thread_id: str, labels: List[str]) -> ListPage:
        """Adds labels (``lbl_…``) to the thread and returns its labels."""
        path = f"/v1/inboxes/{_id(inbox)}/threads/{_id(thread_id)}/labels"
        return cast(ListPage, self._t.request("POST", path, body={"labels": labels}))

    def set_thread_labels(self, inbox: str, thread_id: str, labels: List[str]) -> ListPage:
        """Replaces the thread's labels; ``[]`` clears them."""
        path = f"/v1/inboxes/{_id(inbox)}/threads/{_id(thread_id)}/labels"
        return cast(ListPage, self._t.request("PUT", path, body={"labels": labels}))

    def remove_thread_label(self, inbox: str, thread_id: str, label_id: str) -> ListPage:
        """Takes a label off the thread and returns its labels."""
        path = f"/v1/inboxes/{_id(inbox)}/threads/{_id(thread_id)}/labels/{_id(label_id)}"
        return cast(ListPage, self._t.request("DELETE", path))

    def create_label(self, inbox: str, params: CreateLabelParams) -> InboxLabel:
        return cast(InboxLabel, self._t.request("POST", f"/v1/inboxes/{_id(inbox)}/labels", body=params))

    def list_labels(self, inbox: str) -> ListPage:
        """The inbox's labels, oldest first."""
        return cast(ListPage, self._t.request("GET", f"/v1/inboxes/{_id(inbox)}/labels"))

    def update_label(self, inbox: str, label_id: str, params: UpdateLabelParams) -> InboxLabel:
        return cast(InboxLabel, self._t.request("PATCH", f"/v1/inboxes/{_id(inbox)}/labels/{_id(label_id)}", body=params))

    def delete_label(self, inbox: str, label_id: str) -> InboxDeleted:
        """Deletes the label; it leaves every thread."""
        return cast(InboxDeleted, self._t.request("DELETE", f"/v1/inboxes/{_id(inbox)}/labels/{_id(label_id)}"))


__all__ = [
    "Postilon",
    "Emails",
    "Domains",
    "Templates",
    "Files",
    "Suppressions",
    "Webhooks",
    "ForwardingRules",
    "Inbound",
    "Streams",
    "Analytics",
    "Contacts",
    "ContactProperties",
    "Segments",
    "Topics",
    "Forms",
    "Marketing",
    "Broadcasts",
    "Automations",
    "Events",
    "Inboxes",
]


class ApiKeys(_Resource):
    """API keys of the workspace. A key cannot create one that may do more than itself."""

    def create(self, params: CreateApiKeyParams) -> CreateApiKeyResponse:
        """``POST /v1/api-keys``. The response's ``token`` is the key itself, shown only this once."""
        return cast(CreateApiKeyResponse, self._t.request("POST", "/v1/api-keys", body=params))

    def list(self, *, limit: Optional[int] = None, offset: Optional[int] = None) -> ListPage:
        """Keys without their secret."""
        return cast(ListPage, self._t.request("GET", "/v1/api-keys", query={"limit": limit, "offset": offset}))

    def pause(self, api_key_id: str) -> ApiKey:
        """Stops the key until it is resumed."""
        return cast(ApiKey, self._t.request("POST", f"/v1/api-keys/{_id(api_key_id)}/pause"))

    def resume(self, api_key_id: str) -> ApiKey:
        """Lets a paused key work again. A restricted key cannot resume one that may do more."""
        return cast(ApiKey, self._t.request("POST", f"/v1/api-keys/{_id(api_key_id)}/resume"))

    def revoke(self, api_key_id: str) -> ApiKey:
        """Stops the key at once, for good; it stays listed as ``revoked``."""
        return cast(ApiKey, self._t.request("POST", f"/v1/api-keys/{_id(api_key_id)}/revoke"))

    def delete(self, api_key_id: str) -> Deleted:
        return cast(Deleted, self._t.request("DELETE", f"/v1/api-keys/{_id(api_key_id)}"))


class Credits(_Resource):
    """The workspace's credits. Credits are bought in the dashboard."""

    def get(self, *, tz: Optional[str] = None) -> CreditsResult:
        """``GET /v1/credits``: the balance, the next expiry and the live recipients in the last 24 hours.
        ``tz`` is an IANA time zone for the months of ``monthly_usage`` (default UTC)."""
        return cast(CreditsResult, self._t.request("GET", "/v1/credits", query={"tz": tz}))

    def list_ledger(self, *, limit: Optional[int] = None, offset: Optional[int] = None) -> ListPage:
        """``GET /v1/credits/ledger``: every change of the balance, newest first."""
        return cast(ListPage, self._t.request("GET", "/v1/credits/ledger", query={"limit": limit, "offset": offset}))


class Workspaces(_Resource):
    def usage(self) -> WorkspaceUsage:
        """``GET /v1/workspaces/usage``: domains, members and the request rate against the workspace's limits."""
        return cast(WorkspaceUsage, self._t.request("GET", "/v1/workspaces/usage"))

    def list_audit_log(
        self,
        *,
        type: Optional[str] = None,
        actor: Optional[str] = None,
        days: Optional[int] = None,
        from_: Optional[str] = None,
        to: Optional[str] = None,
        tz: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> ListPage:
        """``GET /v1/workspaces/audit-log``: who changed what, and who signed in (``AuditLogEntry``), newest
        first; kept for a year. ``type`` is the part of the action before the dot, ``actor`` a user ID or
        ``api``. Needs a key with the scope ``custom`` and the permission ``audit_log: read``, which an
        Owner or Admin makes in the dashboard."""
        query = {"type": type, "actor": actor, "days": days, "from": from_, "to": to, "tz": tz, "limit": limit, "offset": offset}
        return cast(ListPage, self._t.request("GET", "/v1/workspaces/audit-log", query=query))
