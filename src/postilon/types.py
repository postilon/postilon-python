"""Request and response shapes of the Postilon API (https://postilon.com/docs/api).

Every shape is a plain ``dict`` at runtime; these ``TypedDict`` definitions are for type
checkers and editors. Field names are the API's own, in snake_case, so a field named ``from``
uses the functional ``TypedDict`` syntax. Times are RFC 3339 strings in UTC.
"""

from typing import Any, Dict, List, Literal, Mapping, Optional, TypedDict, Union

# Lists


class ListPage(TypedDict):
    """One page of a list. Ask for the next with ``offset + count`` while ``has_more`` is true."""

    object: Literal["list"]
    data: List[Dict[str, Any]]
    count: int
    total: int
    has_more: bool


class Deleted(TypedDict):
    deleted: bool


# Emails

EmailStatus = Literal[
    "scheduled", "queued", "sent", "delivered", "opened", "clicked", "bounced", "complained", "suppressed", "failed", "canceled"
]


class Tag(TypedDict):
    name: str
    value: str


class InlineAttachment(TypedDict):
    """A file sent inline, its ``content`` encoded in Base64."""

    filename: str
    content_type: str
    content: str


class _FileAttachmentBase(TypedDict):
    file_id: str


class FileAttachment(_FileAttachmentBase, total=False):
    """A file uploaded earlier with ``files.upload``."""

    filename: str
    content_type: str


Attachment = Union[InlineAttachment, FileAttachment]

_SendEmailRequired = TypedDict("_SendEmailRequired", {"from": str, "to": Union[str, List[str]]})


class _TemplateRefRequired(TypedDict):
    id: str
    """The template's ID or its alias."""


class TemplateRef(_TemplateRefRequired, total=False):
    """A template to send with, as Resend's ``template``: a Postilon template ID or alias and its variables."""

    variables: Mapping[str, Union[str, float]]


class SendEmailParams(_SendEmailRequired, total=False):
    """``from`` is ``hello@acme.com`` or ``Acme <hello@acme.com>``; with a live key its domain must
    be verified. ``subject`` is required unless a template is set."""

    cc: Union[str, List[str]]
    bcc: Union[str, List[str]]
    subject: str
    html: str
    text: str
    reply_to: Union[str, List[str]]
    """One address or a list of up to 10."""
    template_id: str
    """Renders the template's published version: its ID or its alias."""
    variables: Mapping[str, Union[str, float]]
    """Values for ``{{ variable }}`` placeholders, as strings or numbers."""
    template: TemplateRef
    """Resend's form of ``template_id`` and ``variables``; give one form or the other."""
    attachments: List[Attachment]
    headers: Dict[str, str]
    tags: List[Tag]
    scheduled_at: str
    stream: str
    """The sending stream. Left out: the API key's stream, else ``transactional``."""
    store_content: bool
    """``False`` deletes the content right after sending instead of after 30 days."""


SendEmailResponse = TypedDict(
    "SendEmailResponse",
    {
        "id": str,
        "status": Literal["queued", "scheduled"],
        "from": str,
        "to": List[str],
        "environment": Literal["live", "test"],
        "credits_used": int,
        "scheduled_at": Optional[str],
        "created_at": str,
    },
)


class BatchRecipient(TypedDict, total=False):
    to: str
    variables: Mapping[str, Union[str, float]]
    scheduled_at: str
    """When to send this email: RFC 3339 or a phrase such as ``in 1 hour`` or ``tomorrow at 9am``."""


_SendBatchRequired = TypedDict("_SendBatchRequired", {"from": str, "batch": List[BatchRecipient]})


class SendBatchParams(_SendBatchRequired, total=False):
    """``batch`` holds 1 to 100 emails, each with its own recipient, variables and optional
    ``scheduled_at``, all sent in one ``stream``."""

    reply_to: Union[str, List[str]]
    subject: str
    html: str
    text: str
    template_id: str
    template: TemplateRef
    """Resend's form of ``template_id``: only its ``id``, as the variables go on each recipient."""
    stream: str


class SendBatchResponse(TypedDict):
    object: Literal["batch_result"]
    count: int
    data: List[Dict[str, str]]


class EmailEvent(TypedDict, total=False):
    id: str
    email_id: str
    event_type: str
    recipient: str
    metadata: Dict[str, str]
    occurred_at: str


Email = TypedDict(
    "Email",
    {
        "id": str,
        "workspace_id": str,
        "from": str,
        "to": List[str],
        "cc": List[str],
        "bcc": List[str],
        "reply_to": str,
        "subject": str,
        "html": str,
        "text": str,
        "attachments": List[Attachment],
        "variables": Dict[str, str],
        "headers": Dict[str, str],
        "template_id": str,
        "tags": List[Tag],
        "status": EmailStatus,
        "environment": Literal["live", "test"],
        "transport": Literal["rest_api", "rest_api_batch", "smtp_relay"],
        "source": Literal["api", "smtp"],
        "stream": str,
        "credits_used": int,
        "dkim_signed": bool,
        "events": List[EmailEvent],
        "scheduled_at": str,
        "sent_at": str,
        "delivered_at": str,
        "created_at": str,
        "message_id": str,
        "content_purged_at": str,
        "api_key_id": str,
    },
    total=False,
)

# Domains


class DnsRecord(TypedDict, total=False):
    type: str
    name: str
    value: str
    priority: int
    purpose: str
    status: Literal["pending", "verified"]
    required: bool
    """False for a recommended record (DMARC), which is not needed to verify the domain."""


class Domain(TypedDict, total=False):
    id: str
    workspace_id: str
    domain_name: str
    status: Literal["pending", "verified", "failed"]
    dkim_selector: str
    dkim_public_key: str
    dmarc_record: str
    return_path_domain: str
    dns_records: List[DnsRecord]
    open_tracking_enabled: bool
    click_tracking_enabled: bool
    inbound_domain: str
    """The domain (or its subdomain) that receives email; empty while inbound is off."""
    inbound_record: DnsRecord
    """The MX record the inbound domain needs; on a single domain while inbound is on."""
    verified_at: str
    created_at: str


class _CreateDomainRequired(TypedDict):
    domain_name: str


class CreateDomainParams(_CreateDomainRequired, total=False):
    custom_return_path: str
    """The return path's subdomain, as in Resend (``send`` makes it ``send.<domain>``); ``bounces``
    when left out. It cannot be changed once the domain is added."""


class UpdateDomainParams(TypedDict, total=False):
    open_tracking_enabled: bool
    click_tracking_enabled: bool
    inbound_domain: str
    """Receive email on this domain or a subdomain of it; ``""`` turns inbound off."""


class DomainVerification(TypedDict):
    domain: Domain
    dns_verification: Dict[str, Any]


class TrackingDomain(TypedDict, total=False):
    """A domain's tracking subdomain, such as ``links.acme.com``. Without one, ``hostname`` is
    ``None`` and only ``available`` is set."""

    available: bool
    """Whether custom tracking domains can be set up at all."""
    hostname: Optional[str]
    domain_id: str
    status: Literal["pending", "active", "failed"]
    record: DnsRecord
    """The CNAME record to add at your DNS provider, without a proxy."""
    error: str
    checked_at: Optional[str]
    created_at: str


# Templates


class TemplateVariable(TypedDict):
    """A variable a template declares. A send that leaves it out, or sends it empty, gets
    ``fallback_value``; one without a fallback must be given (``422 missing_template_variable``),
    and a ``number`` variable takes a number (``422 invalid_template_variable``)."""

    key: str
    """Letters, digits and underscores, as in ``{{ order_id }}``."""
    type: Literal["string", "number"]
    fallback_value: Optional[Union[str, float]]
    """Of the variable's type, or ``None`` for none."""


class _TemplateVariableKey(TypedDict):
    key: str


class TemplateVariableParams(_TemplateVariableKey, total=False):
    """``type`` defaults to ``string`` and ``fallback_value`` to none."""

    type: Literal["string", "number"]
    fallback_value: Optional[Union[str, float]]


class Template(TypedDict, total=False):
    """Its fields are the draft; emails are sent with the version last published
    (``templates.publish``)."""

    id: str
    workspace_id: str
    name: str
    alias: Optional[str]
    """Usable wherever the template's ID is; ``None`` for none."""
    subject_template: str
    html_template: str
    text_template: str
    variables: List[TemplateVariable]
    design: Optional[Dict[str, Any]]
    """The dashboard's visual editor's blocks and theme; ``None`` for a template written as HTML."""
    status: Literal["draft", "published"]
    """``draft`` until first published, then ``published``."""
    published_at: Optional[str]
    has_unpublished_versions: bool
    """The draft differs from the published version."""
    updated_at: str
    created_at: str


class _CreateTemplateRequired(TypedDict):
    name: str


class CreateTemplateParams(_CreateTemplateRequired, total=False):
    alias: str
    """Unique in the workspace (``409 template_alias_taken``): 1 to 64 lowercase letters, digits,
    hyphens and underscores, such as ``reset-password``."""
    subject_template: str
    html_template: str
    text_template: str
    variables: List[Union[str, TemplateVariableParams]]
    """At most 50, each key once. A plain name is a ``string`` variable without a fallback."""
    design: Optional[Dict[str, Any]]
    """The dashboard's visual editor's blocks and theme, as ``Template["design"]`` returns them."""


class UpdateTemplateParams(TypedDict, total=False):
    """Changes the draft. Fields left out (or empty) keep their current value; ``variables``
    replaces the list (``[]`` clears it)."""

    name: str
    alias: Optional[str]
    """Replaces the alias; ``None`` or ``""`` removes it."""
    subject_template: str
    html_template: str
    text_template: str
    variables: List[Union[str, TemplateVariableParams]]
    design: Optional[Dict[str, Any]]
    """A new ``html_template`` without ``design``, or ``design`` ``None``, makes it an HTML template."""


class UpdateEmailParams(TypedDict):
    """Reschedules a ``scheduled`` email."""

    scheduled_at: str
    """A time in the future: RFC 3339 such as ``2026-11-02T09:00:00Z``, or a phrase such as ``in 2 hours``."""


# Files


class _UploadFileRequired(TypedDict):
    filename: str
    content: str
    """The file encoded in Base64, such as ``base64.b64encode(data).decode()``."""


class UploadFileParams(_UploadFileRequired, total=False):
    content_type: str


class FileObject(TypedDict, total=False):
    id: str
    workspace_id: str
    filename: str
    content_type: str
    size_bytes: int
    expires_at: str
    created_at: str


# Suppressions


class Suppression(TypedDict, total=False):
    id: str
    workspace_id: str
    email_address: str
    reason: Literal["hard_bounce", "complaint", "unsubscribe", "manual"]
    stream: str
    """The stream it applies to; left out for every stream."""
    source_email_id: str
    created_at: str


class _CreateSuppressionRequired(TypedDict):
    email_address: str


class CreateSuppressionParams(_CreateSuppressionRequired, total=False):
    """``reason`` defaults to ``manual``; without ``stream`` the address is suppressed in every stream."""

    reason: Literal["hard_bounce", "complaint", "unsubscribe", "manual"]
    stream: str


# Streams


class Stream(TypedDict):
    """A sending stream: a kind of email, such as receipts, with its own suppressions."""

    name: str
    """1 to 32 lowercase letters, digits or hyphens."""
    description: str
    default: bool
    """True for ``transactional``, which cannot be changed or deleted."""
    created_at: str


class _CreateStreamRequired(TypedDict):
    name: str


class CreateStreamParams(_CreateStreamRequired, total=False):
    description: str


class UpdateStreamParams(TypedDict):
    description: str


# Inbound

AuthResult = str
"""An SPF, DKIM or DMARC result: ``pass``, ``fail``, ``softfail``, ``neutral``, ``none``,
``temperror`` or ``permerror``."""


class InboundAttachment(TypedDict, total=False):
    filename: str
    content_type: str
    size: int
    """Bytes."""
    content_id: str
    """Set for an inline image the HTML shows as ``cid:<content_id>``."""


InboundEmail = TypedDict(
    "InboundEmail",
    {
        "id": str,
        "workspace_id": str,
        "domain_id": str,
        "envelope_from": str,
        "recipient": str,
        "remote_ip": str,
        "from": str,
        "to": List[str],
        "cc": List[str],
        "reply_to": str,
        "subject": str,
        "message_id": str,
        "in_reply_to": str,
        "in_reply_to_email_id": str,
        "references": str,
        "text": str,
        "html": str,
        "headers": Dict[str, List[str]],
        "attachments": List[InboundAttachment],
        "size_bytes": int,
        "spf": AuthResult,
        "dkim": AuthResult,
        "dmarc": AuthResult,
        "spam": bool,
        "credits_used": int,
        "content_purged_at": str,
        "created_at": str,
    },
    total=False,
)
"""One inbound email per recipient; ``headers`` only from ``inbound.get``, and the content is
deleted 30 days after it arrived (``content_purged_at``)."""

# Webhooks

WebhookEventType = Literal[
    "email.sent",
    "email.delivered",
    "email.bounced",
    "email.complained",
    "email.opened",
    "email.clicked",
    "email.failed",
    "email.received",
    "inbox.created",
    "inbox.updated",
    "inbox.deleted",
    "inbox.thread.created",
    "inbox.email.received",
    "inbox.email.sent",
    "inbox.thread.folder.updated",
    "inbox.thread.read.updated",
    "inbox.thread.labels.updated",
]
SubscribedEvent = Union[WebhookEventType, Literal["*"]]
"""An event type, or ``"*"`` for every type, including those added later."""


class Webhook(TypedDict, total=False):
    id: str
    workspace_id: str
    url: str
    description: str
    signing_secret: str
    """``whsec_…``: the key for ``verify_signature``."""
    subscribed_events: List[SubscribedEvent]
    is_active: bool
    failing_since: str
    """When the endpoint's current run of failed deliveries began; absent after a ``2xx``.
    Postilon turns it off after three days."""
    disabled_reason: str
    """Why Postilon turned the endpoint off; absent while it is on or when a member turned it off."""
    created_at: str


class _CreateWebhookRequired(TypedDict):
    url: str
    """HTTPS and reachable from the internet."""


class CreateWebhookParams(_CreateWebhookRequired, total=False):
    description: str
    subscribed_events: List[SubscribedEvent]
    """Leave out to receive every type there is now; ``["*"]`` also gets those added later."""


class UpdateWebhookParams(TypedDict, total=False):
    url: str
    description: str
    subscribed_events: List[SubscribedEvent]
    is_active: bool


class WebhookDelivery(TypedDict, total=False):
    id: str
    webhook_id: str
    workspace_id: str
    url: str
    event_type: str
    payload: str
    """The JSON body that was sent, as a string."""
    signature: str
    response_status: int
    attempt_count: int
    status: Literal["pending", "delivered", "failed"]
    next_attempt_at: str
    last_error: str
    created_at: str


class WebhookEvent(TypedDict):
    """The JSON body Postilon posts to a webhook endpoint. ``data`` depends on ``type``: an email
    event carries ``email_id``, ``recipient``, ``status`` and ``stream``; ``email.received`` carries the
    received email (``inbound_id``, ``text``, ``html``, ``attachments``, ``auth``, ``spam`` …); an
    ``inbox.*`` event carries an ``InboxEventData``."""

    id: str
    type: str
    created_at: str
    workspace_id: str
    data: Dict[str, Any]


InboxEventEmail = TypedDict(
    "InboxEventEmail",
    {
        "id": str,
        "direction": Literal["inbound", "outbound"],
        "from": str,
        "to": List[str],
        "cc": List[str],
        "bcc": List[str],
        "reply_to": List[str],
        "subject": str,
        "message_id": str,
        "attachments": List["InboxAttachment"],
        "read": bool,
        "received_at": str,
    },
    total=False,
)
"""A thread's message as an inbox event carries it, without ``html`` and ``text``: read them with
``inboxes.get_thread_email``. A sent one's ``message_id`` is empty until Amazon SES has accepted it."""

InboxEventData = TypedDict(
    "InboxEventData",
    {
        "source": Literal["api", "dashboard", "system"],
        "inbox_id": str,
        "inbox": "Inbox",
        "thread_id": str,
        "thread": "InboxThread",
        "email_id": str,
        "email": InboxEventEmail,
        "from": "Folder",
        "to": "Folder",
        "read": bool,
        "added": List["InboxLabel"],
        "removed": List["InboxLabel"],
    },
    total=False,
)
"""The ``data`` of an ``inbox.*`` event: ``cast(InboxEventData, event["data"])``. Each has ``source``
(``system`` for mail received and sent) and ``inbox_id``; ``inbox.created`` and ``inbox.updated`` add
``inbox``. Thread events add ``thread_id`` and ``thread`` (as ``inboxes.get_thread`` returns it right
after the change), and then: ``inbox.thread.created``, ``inbox.email.received`` and ``inbox.email.sent``
``email_id`` and ``email``; ``inbox.thread.folder.updated`` the folders ``from`` and ``to``;
``inbox.thread.read.updated`` ``read``; ``inbox.thread.labels.updated`` the labels ``added`` and
``removed``."""


# Analytics


class AnalyticsCounts(TypedDict):
    """``sent`` counts emails by the day they were created; the others by the day it happened,
    once per email."""

    sent: int
    delivered: int
    opened: int
    clicked: int
    bounced: int
    complained: int


class AnalyticsDay(AnalyticsCounts):
    date: str
    """``YYYY-MM-DD`` in the requested time zone."""


class DomainAnalytics(TypedDict):
    domain: str
    emails: int
    delivered: int
    bounced: int
    opened: int
    complained: int
    rates: Dict[str, float]
    """``delivered``, ``bounced``, ``opened`` and ``complained`` in percent of ``emails``."""


class BounceCounts(TypedDict):
    permanent: int
    transient: int
    undetermined: int
    suppressed: int


Analytics = TypedDict(
    "Analytics",
    {
        "from": str,
        "to": str,
        "tz": str,
        "series": List[AnalyticsDay],
        "totals": AnalyticsCounts,
        "rates": Dict[str, float],
        "domains": List[DomainAnalytics],
        "bounces": BounceCounts,
    },
)
"""``GET /v1/analytics``. ``rates`` has ``delivery_rate``, ``bounce_rate`` and ``complaint_rate`` in
percent of emails sent, and ``open_rate`` and ``click_rate`` of emails delivered."""

# Workspace


class WorkspaceUsage(TypedDict):
    domains: int
    domains_limit: int
    """3 until the first top-up; ``-1`` for no limit."""
    api_rate_limit: int
    """Requests per second the workspace may make."""
    members: int
    invited: int
    """Pending invitations."""


# API keys


class ApiKey(TypedDict, total=False):
    id: str
    workspace_id: str
    name: str
    key_prefix: str
    """The key's first characters, to tell it apart; the secret is shown only when it is created."""
    scope: Literal["full_access", "sending_access"]
    environment: Literal["live", "test"]
    domain_id: str
    """Set: the key sends only from this domain."""
    stream: str
    """Set: the key sends only in this stream."""
    last_used_at: str
    expires_at: str
    revoked_at: str
    status: Literal["active", "revoked", "expired"]
    created_at: str


class _CreateApiKeyRequired(TypedDict):
    name: str


class CreateApiKeyParams(_CreateApiKeyRequired, total=False):
    scope: Literal["full_access", "sending_access"]
    """Defaults to ``full_access``; ``sending_access`` can only call ``/v1/emails``."""
    environment: Literal["live", "test"]
    """Defaults to ``live``."""
    expires_in_days: int
    """Days until the key expires, at most 3650; left out, it never expires."""
    domain_id: str
    """The key can only send from this domain."""
    stream: str
    """The key sends in this stream, and only in it."""


class CreateApiKeyResponse(TypedDict):
    api_key: ApiKey
    token: str
    """The key itself (``ps_live_…`` or ``ps_test_…``), shown only this once."""


# Credits


class CreditExpiry(TypedDict):
    at: str
    credits: int


class MonthUsage(TypedDict):
    month: str
    """``YYYY-MM``."""
    credits: int


class Credits(TypedDict):
    credit_balance: int
    next_expiry: Optional[CreditExpiry]
    """The next unused credits to expire (credits last 90 days), or ``None``."""
    live_sent_24h: int
    """Live recipients sent in the last 24 hours."""
    monthly_usage: List[MonthUsage]
    """Credits used per month, the last 12 months with any use, newest first."""


class CreditLedgerEntry(TypedDict, total=False):
    id: str
    workspace_id: str
    amount: int
    """Positive when credits were added, negative when used."""
    balance_after: int
    transaction_type: str
    """Such as ``signup_bonus``, ``topup``, ``auto_recharge``, ``usage`` or ``refund``."""
    description: str
    expires_at: str
    """When credits added by this entry expire."""
    created_at: str


# Audience: contacts, properties, segments and topics

PropertyValue = Union[str, float, bool]
Subscription = Literal["opt_in", "opt_out"]


class Contact(TypedDict, total=False):
    id: str
    """``con_…``"""
    email: str
    first_name: str
    last_name: str
    unsubscribed: bool
    """True stops every broadcast to the contact; transactional email is not affected."""
    properties: Dict[str, PropertyValue]
    created_at: str
    updated_at: str


class SegmentRef(TypedDict):
    id: str


class TopicChoice(TypedDict):
    id: str
    subscription: Subscription


class UpdateContactParams(TypedDict, total=False):
    """Only the fields named change. ``properties`` are merged; a ``None`` value removes one."""

    first_name: str
    last_name: str
    unsubscribed: bool
    properties: Dict[str, Optional[PropertyValue]]
    segments: List[SegmentRef]
    """Segments to add the contact to."""
    topics: List[TopicChoice]


class CreateContactParams(UpdateContactParams):
    email: str
    """Required: one contact per address, kept in lower case."""


class ContactTopic(TypedDict):
    """A contact's subscription to one topic."""

    id: str
    name: str
    description: str
    subscription: Subscription


class SegmentMembership(TypedDict):
    contact: str
    """The contact as named in the request: its ID or address."""
    segment_id: str
    member: bool


class ContactImport(TypedDict, total=False):
    id: str
    """``imp_…``"""
    filename: str
    status: Literal["completed"]
    rows: int
    created: int
    updated: int
    skipped: int
    """Repeats in the file, and existing contacts with ``on_conflict="skip"``."""
    invalid: int
    """Rows without a valid address or with a value of the wrong type."""
    suppressed: int
    """Bounced, complained or unsubscribed addresses, left out."""
    created_at: str


PropertyType = Literal["string", "number", "boolean"]


class ContactProperty(TypedDict, total=False):
    id: str
    key: str
    type: PropertyType
    fallback_value: Optional[PropertyValue]
    """Used in broadcasts when a contact has no value."""
    created_at: str


class _CreateContactPropertyRequired(TypedDict):
    key: str
    """1 to 50 letters, digits or underscores, such as ``company_name``."""
    type: PropertyType


class CreateContactPropertyParams(_CreateContactPropertyRequired, total=False):
    fallback_value: Optional[PropertyValue]


class UpdateContactPropertyParams(TypedDict):
    fallback_value: Optional[PropertyValue]
    """The new fallback; ``None`` removes it. The key and type cannot change."""


class Segment(TypedDict, total=False):
    id: str
    """``seg_…``"""
    name: str
    contact_count: int
    created_at: str


class SegmentParams(TypedDict):
    name: str
    """1 to 100 characters."""


class Topic(TypedDict, total=False):
    id: str
    """``top_…``"""
    name: str
    description: str
    default_subscription: Subscription
    visibility: Literal["public", "private"]
    """``public`` topics are on every contact's preference page; ``private`` ones only for contacts
    who receive them."""
    created_at: str


class UpdateTopicParams(TypedDict, total=False):
    name: str
    """1 to 50 characters."""
    description: str
    """At most 200 characters."""
    visibility: Literal["public", "private"]


class _CreateTopicRequired(TypedDict):
    name: str
    default_subscription: Subscription
    """Cannot change later."""


class CreateTopicParams(_CreateTopicRequired, total=False):
    description: str
    visibility: Literal["public", "private"]
    """Defaults to ``private``."""


class MarketingUsage(TypedDict, total=False):
    """Where the workspace stands against its Marketing plan; a limit of ``-1`` means no limit."""

    contacts: int
    contacts_limit: int
    segments: int
    segments_limit: int
    unsubscribed: int
    properties: int
    topics: int
    emails_this_month: int
    """Broadcast and automation emails sent this calendar month (UTC)."""
    emails_limit: int
    automation_runs_this_month: int
    card_saved: bool
    """Sending broadcasts needs a card on file, on the Free plan too."""
    plan: str
    """``free``, or a paid plan such as ``contacts_5000``."""
    available: bool
    """Whether broadcasts can be sent at all."""


class MarketingSettings(TypedDict):
    postal_address: str
    """The postal address every broadcast shows; at most 300 characters."""


# Broadcasts

BroadcastStatus = Literal["draft", "scheduled", "sending", "sent", "canceled"]


class BroadcastStats(TypedDict):
    recipients: int
    delivered: int
    opened: int
    clicked: int
    bounced: int
    complained: int
    unsubscribed: int
    failed: int
    canceled: int


Broadcast = TypedDict(
    "Broadcast",
    {
        "id": str,
        "name": str,
        "from": str,
        "reply_to": str,
        "subject": str,
        "preview_text": str,
        "segment_id": str,
        "topic_id": str,
        "html": str,
        "text": str,
        "design": Optional[Dict[str, Any]],
        "status": BroadcastStatus,
        "status_reason": str,
        "scheduled_at": Optional[str],
        "sent_at": Optional[str],
        "recipients": int,
        "created_at": str,
        "updated_at": str,
        "stats": BroadcastStats,
    },
    total=False,
)
"""A marketing email to a segment. Lists leave out the content. ``status_reason`` says why a
scheduled broadcast went back to draft unsent (``card_required``, ``contacts_over_limit`` or
``marketing_limit_reached``), and is empty otherwise; ``stats`` is set once it was sent."""

UpdateBroadcastParams = TypedDict(
    "UpdateBroadcastParams",
    {
        "name": str,
        "from": str,
        "reply_to": Union[str, List[str]],
        "subject": str,
        "preview_text": str,
        "segment_id": str,
        "topic_id": str,
        "html": str,
        "text": str,
        "design": Optional[Dict[str, Any]],
    },
    total=False,
)
"""Fields left out keep their value. ``design`` belongs to the dashboard's visual editor."""


class CreateBroadcastParams(UpdateBroadcastParams, total=False):
    send: bool
    """Send (or schedule, with ``scheduled_at``) right away instead of keeping a draft."""
    scheduled_at: str
    """RFC 3339, at most 30 days ahead."""


class BroadcastCancelResult(TypedDict):
    broadcast: Broadcast
    canceled_emails: int


class BroadcastTestResult(TypedDict):
    sent: int
    email_ids: List[str]


class BroadcastRecipient(TypedDict, total=False):
    email_id: str
    to: str
    status: EmailStatus
    sent_at: Optional[str]


# Automations and events


class AutomationTrigger(TypedDict, total=False):
    type: Literal["event", "segment", "property"]
    event_name: str
    segment_id: str
    property: str


class _AutomationStepRequired(TypedDict):
    key: str
    type: Literal[
        "send_email",
        "delay",
        "condition",
        "wait_for_event",
        "add_to_segment",
        "contact_update",
        "topic_update",
        "skip_repeats",
        "contact_delete",
    ]
    config: Dict[str, Any]
    """``send_email``: ``from``, ``reply_to`` (an address or a list), ``subject``, ``html`` …; ``delay``: ``{"duration": "3 days"}``;
    ``condition``: a rule, or ``and`` / ``or`` of rules; ``wait_for_event``: ``event_name``, optional
    ``timeout`` (``"3 days"``, at most and by default ``"30 days"``) and ``filter_rule`` (a condition on
    the event that arrives); ``add_to_segment``: ``{"segment_id": "seg_…"}``; ``contact_update``: any of
    ``first_name``, ``last_name``, ``unsubscribed`` and ``properties``, as ``contacts.update`` takes them
    (``properties`` are merged, and ``None`` removes one), each value fixed or a variable such as
    ``{"var": "event.plan"}`` or ``{"var": "contact.first_name"}``; ``topic_update``:
    ``{"topic_id": "top_…", "subscription": "opt_in"}`` (or ``opt_out``); ``skip_repeats``:
    ``{"skip": "for", "duration": "7 days"}`` or ``{"skip": "always"}``; ``contact_delete``: ``{}``."""


class AutomationStep(_AutomationStepRequired, total=False):
    branches: "AutomationStepBranches"
    """On a condition only: the run goes on in ``condition_met`` or ``condition_not_met`` instead of
    ending when the condition is not met. Such a condition is the last step of its list."""


class AutomationStepBranches(TypedDict):
    """A condition's two branches, nested at most 5 deep; an empty one ends the run."""

    condition_met: List[AutomationStep]
    condition_not_met: List[AutomationStep]


class AutomationStats(TypedDict):
    runs: int
    running: int
    completed: int
    failed: int
    canceled: int
    skipped: int
    quota_exceeded: int
    emails: int


class Automation(TypedDict, total=False):
    id: str
    """``aut_…``"""
    name: str
    status: Literal["draft", "active", "paused"]
    trigger: AutomationTrigger
    steps: List[AutomationStep]
    activated_at: Optional[str]
    created_at: str
    updated_at: str
    stats: AutomationStats
    """Only from ``automations.get``."""


class UpdateAutomationParams(TypedDict, total=False):
    """An active automation can change only its ``name``; pause it first."""

    name: str
    trigger: AutomationTrigger
    steps: List[AutomationStep]


class CreateAutomationParams(UpdateAutomationParams, total=False):
    status: Literal["draft", "active"]
    """``active`` activates it right away; the default is ``draft``."""


RunStatus = Literal["running", "completed", "failed", "canceled", "skipped", "quota_exceeded"]


class RunStep(TypedDict, total=False):
    key: str
    type: str
    status: Literal["completed", "skipped", "waiting", "failed"]
    reason: str
    """Such as ``contact_deleted``, ``already_in_segment``, ``no_change``, ``segment_not_found``,
    ``topic_not_found``, ``property_not_found``, ``property_type_mismatch``, ``skip_repeats``, or
    ``received`` or ``timed_out`` for a ``wait_for_event`` step."""
    branch: Literal["condition_met", "condition_not_met"]
    """The branch a condition with branches took."""
    email_id: str
    segment_id: str
    """The segment an ``add_to_segment`` step added the contact to."""
    changes: "ContactChanges"
    """What a ``contact_update`` step changed."""
    topic_id: str
    """The topic a ``topic_update`` step changed."""
    subscription: Literal["opt_in", "opt_out"]
    """What a ``topic_update`` step set."""
    event_name: str
    """The event a ``wait_for_event`` step waits for."""
    until: str
    """When a ``wait_for_event`` step stops waiting."""
    started_at: str
    completed_at: Optional[str]


class ContactChanges(TypedDict, total=False):
    """The new values of the fields a ``contact_update`` step changed."""

    first_name: str
    last_name: str
    unsubscribed: bool
    properties: Dict[str, Optional[PropertyValue]]
    """The properties that changed; a removed one is ``None``."""


class AutomationRun(TypedDict, total=False):
    id: str
    """``run_…``"""
    automation_id: str
    contact_id: str
    email: str
    status: RunStatus
    status_reason: str
    """Such as ``contact_deleted``, ``skip_repeats``, ``marketing_limit_reached``, ``card_required`` or
    ``internal_error``."""
    current_step: str
    payload: Dict[str, Any]
    steps: List[RunStep]
    wait_events: Dict[str, Dict[str, Any]]
    """The payloads of the events its ``wait_for_event`` steps received, by event name."""
    next_run_at: Optional[str]
    started_at: str
    completed_at: Optional[str]
    created_at: str
    retry_of: str
    """The failed run this run retries."""
    retried_run_id: str
    """The run that retries this one."""


EventFieldType = Literal["string", "number", "boolean", "date"]


class CustomEvent(TypedDict, total=False):
    id: str
    """``cev_…``"""
    name: str
    schema: Optional[Dict[str, EventFieldType]]
    received_30d: int
    last_received_at: Optional[str]
    created_at: str
    updated_at: str


class _CreateEventRequired(TypedDict):
    name: str
    """1 to 100 letters, digits, ``.``, ``:``, ``-`` or ``_``, such as ``user.created``."""


class CreateEventParams(_CreateEventRequired, total=False):
    schema: Dict[str, EventFieldType]


class UpdateEventParams(TypedDict):
    schema: Optional[Dict[str, EventFieldType]]
    """Replaces the schema."""


class _SendEventRequired(TypedDict):
    event: str


class SendEventParams(_SendEventRequired, total=False):
    """Name the contact with exactly one of ``email`` and ``contact_id``."""

    email: str
    contact_id: str
    payload: Dict[str, Any]
    """At most 32 KB; checked against the event's schema."""


class SendEventResponse(TypedDict):
    object: Literal["event"]
    event: str
    runs_started: int


# Inboxes

Folder = Literal["inbox", "sent", "archive", "spam", "trash"]


class Inbox(TypedDict, total=False):
    object: Literal["inbox"]
    id: str
    """``ibx_…``"""
    domain_id: str
    email_address: str
    name: str
    from_name: str
    """The name recipients see on email the inbox sends."""
    receiving: bool
    """False while the address is not on the domain's inbound domain: no mail arrives."""
    unread: int
    """Threads in the ``inbox`` folder with an unread message."""
    last_received: Optional[str]
    created_at: str
    updated_at: str


class UpdateInboxParams(TypedDict, total=False):
    name: str
    from_name: str
    """``""`` removes it."""


class CreateInboxParams(UpdateInboxParams):
    email_address: str
    """Required: an address on one of the workspace's inbound domains."""


class InboxDeleted(TypedDict):
    object: str
    id: str
    deleted: bool


class InboxLabel(TypedDict, total=False):
    id: str
    """``lbl_…``"""
    name: str
    color: str
    """``#RRGGBB``"""
    created_at: str


class UpdateLabelParams(TypedDict, total=False):
    name: str
    color: str
    """``#RRGGBB``"""


class _CreateLabelRequired(TypedDict):
    name: str
    """Unique in the inbox regardless of case."""


class CreateLabelParams(_CreateLabelRequired, total=False):
    color: str
    """``#RRGGBB``; picked for you when left out."""


InboxThread = TypedDict(
    "InboxThread",
    {
        "object": Literal["inbox_thread"],
        "id": str,
        "inbox_id": str,
        "subject": str,
        "folder": Folder,
        "labels": List[InboxLabel],
        "read": bool,
        "from": str,
        "to": List[str],
        "email_count": int,
        "unread_count": int,
        "has_attachment": bool,
        "snippet": str,
        "received_at": str,
        "created_at": str,
    },
    total=False,
)
"""A conversation (``thr_…``); ``from``, ``to``, ``has_attachment``, ``snippet`` and ``received_at``
come from its latest message."""


class UpdateThreadParams(TypedDict, total=False):
    read: bool
    folder: Literal["inbox", "archive", "spam", "trash"]


class InboxAttachment(TypedDict, total=False):
    index: int
    """Download a received one from ``inbound.attachment(email_id, index)``."""
    filename: str
    content_type: str
    size: int


InboxMessage = TypedDict(
    "InboxMessage",
    {
        "id": str,
        "thread_id": str,
        "direction": Literal["inbound", "outbound"],
        "from": str,
        "to": List[str],
        "cc": List[str],
        "bcc": List[str],
        "reply_to": List[str],
        "subject": str,
        "message_id": str,
        "html": str,
        "text": str,
        "attachments": List[InboxAttachment],
        "read": bool,
        "status": str,
        "content_purged_at": str,
        "received_at": str,
    },
    total=False,
)
"""A message in a thread: ``inb_…`` when received, ``msg_…`` when sent (with its delivery ``status``)."""


class _InboxEmailRequired(TypedDict):
    to: Union[str, List[str]]
    subject: str


class InboxEmailParams(_InboxEmailRequired, total=False):
    """A new email from the inbox, starting a thread; ``html`` or ``text`` is required."""

    cc: Union[str, List[str]]
    bcc: Union[str, List[str]]
    html: str
    text: str
    attachments: List[Attachment]


class ReplyParams(TypedDict, total=False):
    """``html`` or ``text`` is required. The subject defaults to ``Re:`` and the thread's."""

    html: str
    text: str
    subject: str
    cc: Union[str, List[str]]
    bcc: Union[str, List[str]]
    reply_all: bool
    """Also copy the message's other recipients."""
    attachments: List[Attachment]


InboxEmailResponse = TypedDict(
    "InboxEmailResponse",
    {
        "id": str,
        "status": Literal["queued", "scheduled"],
        "from": str,
        "to": List[str],
        "environment": Literal["live", "test"],
        "credits_used": int,
        "scheduled_at": Optional[str],
        "created_at": str,
        "thread_id": str,
    },
)
