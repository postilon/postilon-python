"""Request and response shapes of the Postilon API (https://postilon.com/docs/api).

Every shape is a plain ``dict`` at runtime; these ``TypedDict`` definitions are for type
checkers and editors. Field names are the API's own, in snake_case, so a field named ``from``
uses the functional ``TypedDict`` syntax. Times are RFC 3339 strings in UTC.
"""

from typing import Any, Dict, List, Literal, Mapping, Optional, TypedDict, Union

# Lists


class EmailEventPage(TypedDict):
    """A page of email events, oldest first."""

    object: Literal["list"]
    data: List[Dict[str, Any]]  # the same objects as a webhook gets, but data.status is the email's status now
    has_more: bool
    next_cursor: Optional[str]  # pass it as after next time, also when has_more is false; None when no event was found yet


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


class _InlineAttachmentBase(TypedDict):
    filename: str
    content_type: str
    content: str


class InlineAttachment(_InlineAttachmentBase, total=False):
    """A file sent inline, its ``content`` encoded in Base64."""

    content_id: str
    """Shows an image inside the HTML, as ``cid:<content_id>``, instead of as an attachment."""


class _FileAttachmentBase(TypedDict):
    file_id: str


class FileAttachment(_FileAttachmentBase, total=False):
    """A file uploaded earlier with ``files.upload``."""

    filename: str
    content_type: str
    content_id: str
    """Shows an image inside the HTML, as ``cid:<content_id>``, instead of as an attachment."""


class _UrlAttachmentBase(TypedDict):
    path: str


class UrlAttachment(_UrlAttachmentBase, total=False):
    """A file that Postilon downloads from its public URL, ``path``, when it accepts the email."""

    filename: str
    """By default the last part of the URL."""
    content_type: str
    """By default the type the server gives the file."""
    content_id: str
    """Shows an image inside the HTML, as ``cid:<content_id>``, instead of as an attachment."""


Attachment = Union[InlineAttachment, FileAttachment, UrlAttachment]

_SendEmailRequired = TypedDict("_SendEmailRequired", {"from": str, "to": Union[str, List[str]]})


class _TemplateRefRequired(TypedDict):
    id: str
    """The template's ID or its alias."""


class _EmailThrottleRequired(TypedDict):
    key: str
    """A name for this kind of email, such as ``low-stock``: at most 100 characters."""
    window: str
    """A whole number and a unit, such as ``10 minutes``, ``1 day`` or ``2 weeks``: 1 minute to 30 days."""


class EmailThrottle(_EmailThrottleRequired, total=False):
    """At most ``limit`` emails with the same ``key`` reach one person within ``window``; others fail
    and cost nothing."""

    limit: int
    """1 to 100. Default 1."""


class EmailDigest(TypedDict):
    """One email for all those with the same ``key`` to one person: the first waits for ``window``, and
    the others only add their variables to it. The content has ``{{digest.count}}`` and
    ``{{#each digest.items}}``."""

    key: str
    """A name for this kind of email, such as ``comments``: at most 100 characters."""
    window: str
    """A whole number and a unit, such as ``30 minutes`` or ``1 day``: 1 minute to 30 days, from the first email."""


class SentEmailDigest(EmailDigest):
    """The digest of an email read from the API."""

    count: int
    """How many requests the email stands for."""


class TemplateRef(_TemplateRefRequired, total=False):
    """A template to send with, as Resend's ``template``: a Postilon template ID or alias and its variables."""

    variables: Mapping[str, Any]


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
    variables: Mapping[str, Any]
    """Values for ``{{ variable }}`` placeholders and ``{{#if}}`` and ``{{#each}}`` blocks: text, numbers, booleans, lists and dicts."""
    template: TemplateRef
    """Resend's form of ``template_id`` and ``variables``; give one form or the other."""
    attachments: List[Attachment]
    headers: Dict[str, str]
    tags: List[Tag]
    scheduled_at: str
    expires_at: str
    """When the email is no longer of use, such as ``in 10 minutes`` for a sign-in code: one not sent by
    then fails, and its credits are returned. Read as ``scheduled_at``, and after it."""
    stream: str
    """The sending stream. Left out: the API key's stream, else ``transactional``."""
    store_content: bool
    """``False`` deletes the content right after sending instead of after 30 days."""
    language: str
    """Chooses the template's translation, such as ``id`` or ``pt-BR``. Without one in the language,
    ``pt-BR`` takes ``pt``, and then the template's main content. Needs a template."""
    topic_id: str
    """Send only to people who receive this topic; the email fails for anyone who opted out of it."""
    throttle: EmailThrottle
    """Sends the person only so many of these emails in a time window. The email then has one recipient."""
    digest: EmailDigest
    """Collects emails of this kind to the person into one; a later one returns the ``id`` of the email
    it joined. The email then has one recipient, no attachments and no ``scheduled_at``. Not in a batch."""
    open_tracking: bool
    """Whether opens are tracked, whatever the domain's setting. Left out: the domain's setting."""
    click_tracking: bool
    """As ``open_tracking``, for clicks."""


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
    variables: Mapping[str, Any]
    language: str
    """Chooses the template's translation for this email, as in ``SendEmailParams``."""
    scheduled_at: str
    """When to send this email: RFC 3339 or a phrase such as ``in 1 hour`` or ``tomorrow at 9am``."""


_SendBatchRequired = TypedDict("_SendBatchRequired", {"from": str, "batch": List[BatchRecipient]})


class SendBatchParams(_SendBatchRequired, total=False):
    """``batch`` holds 1 to 1,000 emails, each with its own recipient, variables and optional
    ``scheduled_at``, all sent in one ``stream``."""

    reply_to: Union[str, List[str]]
    subject: str
    html: str
    text: str
    template_id: str
    template: TemplateRef
    """Resend's form of ``template_id``: only its ``id``, as the variables go on each recipient."""
    stream: str
    expires_at: str
    """When these emails are no longer of use, as in ``SendEmailParams``."""
    topic_id: str
    """Send only to people who receive this topic; an email to anyone who opted out of it fails."""
    throttle: EmailThrottle
    """Sends each person only so many of these emails in a time window."""
    open_tracking: bool
    """Whether opens are tracked, whatever the domain's setting. Left out: the domain's setting."""
    click_tracking: bool
    """As ``open_tracking``, for clicks."""


class BatchError(TypedDict):
    """An email a permissive batch left out. ``index`` is its place in the request, from 0."""

    index: int
    code: str
    message: str


class _SendBatchResponseRequired(TypedDict):
    object: Literal["batch_result"]
    count: int
    data: List[Dict[str, str]]


class SendBatchResponse(_SendBatchResponseRequired, total=False):
    errors: List[BatchError]
    """Only with ``batch_validation="permissive"``."""


class EmailEvent(TypedDict, total=False):
    id: str
    email_id: str
    event_type: str
    recipient: str
    metadata: Dict[str, str]
    occurred_at: str


class EmailAttachment(TypedDict, total=False):
    """``content`` is there until the email's content is deleted; never for an email with more than
    10 MB of attachments, which are deleted once it is sent."""

    file_id: str
    filename: str
    content_type: str
    content: str
    content_id: str
    size_bytes: int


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
        "attachments": List[EmailAttachment],
        "variables": Dict[str, Any],
        "headers": Dict[str, str],
        "template_id": str,
        "tags": List[Tag],
        "status": EmailStatus,
        "environment": Literal["live", "test"],
        "transport": Literal["rest_api", "rest_api_batch", "smtp_relay", "broadcast", "broadcast_test", "inbox", "forward"],
        "source": Literal["api", "smtp"],
        "stream": str,
        "credits_used": int,
        "dkim_signed": bool,
        "language": str,
        "topic_id": str,
        "throttle": EmailThrottle,
        "digest": SentEmailDigest,
        "open_tracking": bool,
        "click_tracking": bool,
        "events": List[EmailEvent],
        "scheduled_at": str,
        "expires_at": str,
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
    tls: Literal["opportunistic", "enforced"]
    """``enforced``: email is not delivered to servers without TLS."""
    inbound_domain: str
    """The domain (or its subdomain) that receives email; empty while inbound is off."""
    inbound_record: DnsRecord
    """The MX record the inbound domain needs; on a single domain while inbound is on."""
    verified_elsewhere: bool
    """Another workspace has this domain verified. It moves here once this workspace's records replace
    theirs in DNS and ``domains.verify`` finds them. On a single domain that is not verified yet."""
    dkim_missing_since: str
    """Since when DNS has not had the DKIM record of this verified domain; absent while the record is there."""
    verified_at: str
    created_at: str


class _CreateDomainRequired(TypedDict):
    domain_name: str


class CreateDomainParams(_CreateDomainRequired, total=False):
    custom_return_path: str
    """The return path's subdomain, as in Resend (``send`` makes it ``send.<domain>``); ``bounces``
    when left out. It cannot be changed once the domain is added."""
    tls: Literal["opportunistic", "enforced"]
    """``enforced``: email is not delivered to servers without TLS. ``opportunistic`` when left out."""


class UpdateDomainParams(TypedDict, total=False):
    open_tracking_enabled: bool
    click_tracking_enabled: bool
    tls: Literal["opportunistic", "enforced"]
    """``enforced``: email is not delivered to servers without TLS."""
    inbound_domain: str
    """Receive email on this domain or a subdomain of it; ``""`` turns inbound off."""


class DomainConnectURL(TypedDict):
    purpose: Literal["mail"]
    url: str


class DomainConnectLink(TypedDict, total=False):
    object: Literal["connect_link"]
    supported: bool
    """Whether the domain's DNS provider can add the records for you; only Cloudflare for now."""
    dns_provider: str
    """Only when supported: ``cloudflare``."""
    links: List[DomainConnectURL]
    """Only when supported; empty when DNS has every record."""


class DmarcSource(TypedDict):
    """A sender of mail in a domain's name."""

    name: str
    """``Postilon``, the organization the servers belong to, such as ``google.com``, or an IP address."""
    postilon: bool
    ips: int
    """How many IP addresses it sent from."""
    messages: int
    passed: int
    dkim: int
    spf: int
    quarantined: int
    rejected: int


class DmarcReport(TypedDict):
    """A domain's DMARC record, and what mail providers reported about the mail sent in its name."""

    host: str
    """Where the record is, or belongs: ``_dmarc.<domain>``."""
    record: str
    """The record DNS has now, ``""`` without one."""
    policy: str
    """``none``, ``quarantine``, ``reject``, or ``""`` without a record."""
    reporting: bool
    """The record sends reports to Postilon."""
    suggested_record: str
    """The record that also sends reports to Postilon."""
    days: int
    reports: int
    reporters: List[str]
    first_report_at: Optional[str]
    last_report_at: Optional[str]
    messages: int
    passed: int
    """Messages that passed DMARC: SPF or DKIM, for the domain itself."""
    sources: List[DmarcSource]
    """The senders with most messages first, at most 100."""


class DnsProblem(TypedDict):
    """A mistake in a DNS record, in ``dns_verification["problems"]`` while a domain is not verified."""

    record: Literal["dkim", "return_path", "dmarc"]
    code: Literal["name_doubled", "wrong_name", "wrong_value", "value_cut", "value_quoted", "not_a_cname"]
    message: str
    """What is wrong and how to correct it."""


class DomainVerification(TypedDict):
    domain: Domain
    dns_verification: Dict[str, Any]
    """Which records were found in DNS and, while the domain is not verified, ``problems``: a list of
    ``DnsProblem``. A record that DNS does not have at all is not listed."""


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


_CheckEmailFrom = TypedDict("_CheckEmailFrom", {"from": str}, total=False)


class CheckEmailParams(_CheckEmailFrom, total=False):
    """An email or template to check; placeholders may stay in. With ``from`` the sender is checked too."""

    subject: str
    html: str
    text: str


class _EmailIssue(TypedDict):
    code: str
    """Such as ``broken_link`` or ``missing_text``; new ones may be added."""
    severity: Literal["error", "warning"]
    message: str


class EmailIssue(_EmailIssue, total=False):
    clients: List[str]
    """With ``limited_support``: the email apps that do not support it, such as ``Outlook for Windows (classic)``."""


class SpamRule(TypedDict):
    name: str
    """SpamAssassin's name for it, such as ``SUBJ_ALL_CAPS``."""
    score: float
    description: str


class SpamScore(TypedDict):
    """SpamAssassin's opinion of an email's content; it knows nothing of the sender's reputation."""

    score: float
    """Lower is better."""
    threshold: float
    """The score from which SpamAssassin calls an email spam, 5."""
    rules: List[SpamRule]
    """What raises the score, the most first."""


class CheckedLink(TypedDict):
    url: str
    type: Literal["link", "image"]
    status: Literal["ok", "broken", "unreachable", "unverified", "skipped"]
    status_code: int
    """The HTTP status; 0 without an answer."""


class EmailCheck(TypedDict):
    passed: bool
    """No issue is an ``error``."""
    issues: List[EmailIssue]
    links: List[CheckedLink]
    spam: Optional[SpamScore]
    """How much the content looks like spam; ``None`` for an email over 500 KB, and when no score could be had."""


Confidence = Literal["low", "medium", "high", ""]


class AddressChecks(TypedDict):
    """How sure Postilon is that each is true of an address; empty without an answer."""

    syntax: Confidence
    """It is written as an address."""
    dns: Confidence
    """The domain can receive email."""
    mailbox: Confidence
    """The mailbox exists."""
    disposable: Confidence
    """It is a temporary address."""
    role: Confidence
    """It belongs to a role, such as info@, not a person."""
    random: Confidence
    """It looks like random text."""


class EmailValidation(TypedDict):
    email: str
    result: Literal["deliverable", "risky", "undeliverable", "unknown"]
    """``unknown`` only comes from ``validate_batch``."""
    reason: Optional[str]
    """Why it is not deliverable: ``invalid_syntax``, ``no_mail_server``, ``mailbox_not_found``,
    ``disposable``, ``random``, ``role_address`` or ``low_confidence``; new ones may be added."""
    checks: Optional[AddressChecks]
    """``None`` when the address was not looked up."""
    credits_used: int
    """40, or 0 with a test key or when the address was not looked up."""


class SharedEmail(TypedDict):
    url: str
    """The page that shows the email. Links in the email do not work there."""
    expires_at: str
    """When the link stops working, 48 hours after it was made."""


class EmailValidationList(TypedDict):
    data: List[EmailValidation]
    """In the order of the request. An address without an answer has the ``result`` ``unknown`` and the
    ``reason`` ``unavailable``, and cost nothing."""
    credits_used: int


class TemplateVariable(TypedDict):
    """A variable a template declares. A send that leaves it out, or sends it empty, gets
    ``fallback_value``; one without a fallback must be given (``422 missing_template_variable``),
    and a ``number`` variable takes a number (``422 invalid_template_variable``)."""

    key: str
    """Letters, digits and underscores, as in ``{{ order_id }}``."""
    type: Literal["string", "number", "list"]
    fallback_value: Optional[Union[str, float]]
    """Of the variable's type, or ``None`` for none."""


class _TemplateVariableKey(TypedDict):
    key: str


class TemplateVariableParams(_TemplateVariableKey, total=False):
    """``type`` defaults to ``string`` and ``fallback_value`` to none."""

    type: Literal["string", "number", "list"]
    fallback_value: Optional[Union[str, float]]


class _TranslationLanguage(TypedDict):
    language: str


class TemplateTranslation(_TranslationLanguage, total=False):
    """A template's content in another language, such as ``id`` or ``pt-BR``; each language once.
    Without a subject it takes the main one, and without HTML and text the main body."""

    subject_template: str
    html_template: str
    text_template: str
    design: Optional[Dict[str, Any]]


class _CreateEditorSessionRequired(TypedDict):
    origins: List[str]
    """The sites that may show the editor, 1 to 10, such as ``https://app.acme.com``;
    ``http://localhost:3000`` works too."""


class CreateEditorSessionParams(_CreateEditorSessionRequired, total=False):
    customer: str
    """Your own ID or name for whoever edits, up to 100 characters. Their uploaded images are shown
    only to the same customer, and the audit log names them. The template's ID when left out."""
    can_publish: bool
    """Let them publish. Without it they save drafts, which you publish with ``templates.publish``."""
    expires_in: int
    """Seconds until the session ends, 300 to 43200 (12 hours); an hour when left out."""


class EditorSession(TypedDict, total=False):
    """Lets someone without a Postilon account edit one template."""

    id: str
    template_id: str
    origins: List[str]
    customer: str
    can_publish: bool
    expires_at: str
    created_at: str
    url: str
    """The address for the iframe. It holds the session's token and is shown only here: give it to
    nobody but the person who edits."""


class TemplateVersion(TypedDict, total=False):
    """A version a template was published in; the highest is the one emails use. ``list_versions``
    leaves out ``html_template``, ``text_template``, ``variables``, ``design``, ``translations`` and
    ``layout_id``."""

    template_id: str
    version: int
    """Counts from 1."""
    subject_template: str
    published_at: str
    html_template: str
    text_template: str
    variables: List[TemplateVariable]
    design: Optional[Dict[str, Any]]
    translations: List[TemplateTranslation]
    layout_id: Optional[str]


class Template(TypedDict, total=False):
    """Its fields are the draft; emails are sent with the version last published
    (``templates.publish``)."""

    id: str
    workspace_id: str
    type: Literal["template", "layout"]
    """A ``layout`` holds what templates share, such as a header and footer, around ``{{ @content }}``."""
    name: str
    alias: Optional[str]
    """Usable wherever the template's ID is; ``None`` for none."""
    folder: Optional[str]
    """The folder it is kept in, by name; ``None`` for none."""
    subject_template: str
    html_template: str
    text_template: str
    variables: List[TemplateVariable]
    design: Optional[Dict[str, Any]]
    """The dashboard's visual editor's blocks and theme; ``None`` for a template written as HTML."""
    translations: List[TemplateTranslation]
    """The content in other languages; an email's ``language`` chooses one."""
    layout_id: Optional[str]
    """The layout the content is sent in; ``None`` for none."""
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
    folder: str
    """The folder to keep it in, by name: one line of at most 60 characters."""
    subject_template: str
    html_template: str
    text_template: str
    variables: List[Union[str, TemplateVariableParams]]
    """At most 50, each key once. A plain name is a ``string`` variable without a fallback."""
    design: Optional[Dict[str, Any]]
    """The dashboard's visual editor's blocks and theme, as ``Template["design"]`` returns them."""
    translations: List[TemplateTranslation]
    """The content in other languages, at most 50."""
    type: Literal["template", "layout"]
    """``layout`` makes a layout: its HTML and text each need ``{{ @content }}`` once, where the content of
    the templates that use it goes. It cannot change later."""
    layout_id: Optional[str]
    """The layout to send the content in, by its ID or alias."""


class UpdateTemplateParams(TypedDict, total=False):
    """Changes the draft. Fields left out (or empty) keep their current value; ``variables``
    replaces the list (``[]`` clears it)."""

    name: str
    alias: Optional[str]
    """Replaces the alias; ``None`` or ``""`` removes it."""
    folder: Optional[str]
    """Moves it to this folder; ``None`` or ``""`` takes it out."""
    subject_template: str
    html_template: str
    text_template: str
    variables: List[Union[str, TemplateVariableParams]]
    design: Optional[Dict[str, Any]]
    """A new ``html_template`` without ``design``, or ``design`` ``None``, makes it an HTML template."""
    translations: List[TemplateTranslation]
    """Replaces the whole list (``[]`` clears it)."""
    layout_id: Optional[str]
    """Replaces the layout; ``None`` or ``""`` removes it."""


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


class SuppressionImport(TypedDict):
    rows: int
    """Rows in the file, without the header."""
    added: int
    existing: int
    """Rows already on the list, or repeated in the file."""
    invalid: int
    """Rows without a valid address."""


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
    download_url: str
    """Downloads the file without an API key until ``expires_at``, 72 hours after the event or the answer.
    In webhook events and ``inbound.get``; absent when the email is marked as spam."""
    expires_at: str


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
        "forwards": List["InboundForward"],
        "created_at": str,
    },
    total=False,
)
"""One inbound email per recipient; ``headers`` and ``forwards`` only from ``inbound.get``, and the
content is deleted 30 days after it arrived (``content_purged_at``)."""


class InboundForward(TypedDict, total=False):
    """One time a received email was forwarded, or could not be."""

    to: List[str]
    automatic: bool
    """Whether a forwarding rule did it."""
    email_id: str
    """The forwarded email; empty when it could not be sent."""
    status: str
    """The forwarded email's status, or ``not_sent``."""
    error: str
    """Why it could not be sent."""
    created_at: str


ForwardInboundParams = TypedDict("ForwardInboundParams", {"to": Union[str, List[str]], "from": str}, total=False)
"""``to``: one address or up to 50. ``from``: an address on a verified domain; by default the address
that received the email, under its sender's name."""


class ForwardingRule(TypedDict, total=False):
    """Sends the emails received at an address, or at a whole inbound domain, on to other addresses, to a
    webhook, or both.

    A rule with conditions takes only emails that meet all of them; one without takes those that no other
    rule of the recipient took."""

    id: str
    workspace_id: str
    domain_id: str
    recipient: str
    """An address, or ``*@reply.acme.com`` for every address there without a rule of its own."""
    from_contains: str
    """The sender's name or address must contain this, in any case; empty for any sender."""
    subject_contains: str
    """The subject must contain this, in any case; empty for any subject."""
    header_name: str
    """Another header the email must have; empty for none."""
    header_contains: str
    """One of that header's values must contain this, in any case; empty for any value."""
    regex: bool
    """The three texts are regular expressions."""
    forward_to: List[str]
    webhook_id: Optional[str]
    """The webhook that gets ``email.received`` for the emails the rule takes."""
    enabled: bool
    receiving: bool
    """False when the recipient is no longer on an inbound domain."""
    created_at: str
    updated_at: str


class UpdateForwardingRuleParams(TypedDict, total=False):
    from_contains: str
    """Only emails whose sender's name or address contains this, in any case, such as ``@stripe.com``. Up to 200 characters."""
    subject_contains: str
    """Only emails whose subject contains this, in any case. Up to 200 characters."""
    header_name: str
    """Only emails with this header, such as ``List-Id``."""
    header_contains: str
    """Only emails with this in one of that header's values, in any case. Up to 200 characters."""
    regex: bool
    """Read ``from_contains``, ``subject_contains`` and ``header_contains`` as regular expressions (RE2), in any case."""
    forward_to: Union[str, List[str]]
    """One address or up to 5; each gets its own copy. A rule needs this, a ``webhook_id``, or both."""
    webhook_id: Optional[str]
    """A webhook that gets ``email.received`` for the emails the rule takes, whichever events it is subscribed to."""
    enabled: bool


class CreateForwardingRuleParams(UpdateForwardingRuleParams, total=False):
    recipient: str
    """Required: an address on one of your inbound domains, or ``*@reply.acme.com`` for every address there."""

# Webhooks

WebhookEventType = Literal[
    "email.sent",
    "email.delivered",
    "email.delivery_delayed",
    "email.bounced",
    "email.complained",
    "email.opened",
    "email.clicked",
    "email.failed",
    "email.received",
    "contact.created",
    "contact.updated",
    "contact.deleted",
    "domain.created",
    "domain.updated",
    "domain.deleted",
    "suppression.added",
    "suppression.removed",
    "credits.low",
    "quota.low",
    "inbox.created",
    "inbox.updated",
    "inbox.deleted",
    "inbox.thread.created",
    "inbox.email.received",
    "inbox.email.sent",
    "inbox.thread.folder.updated",
    "inbox.thread.read.updated",
    "inbox.thread.labels.updated",
    "inbox.thread.assigned",
    "inbox.thread.unassigned",
    "inbox.draft.created",
    "inbox.draft.updated",
    "inbox.draft.deleted",
    "inbox.draft.sent",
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
    batch: bool
    """Events are collected for a few seconds and sent as a list of up to 100 in one request."""
    header_names: List[str]
    """The names of the headers you add to its requests, sorted. Their values are not shown again."""
    streams: List[str]
    """The streams whose email events it gets; empty for every stream."""
    old_secret_expires_at: str
    """Until when requests are signed with the old secret too, after ``rotate_secret``; absent otherwise."""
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
    batch: bool
    """``True`` collects events for up to 5 seconds and posts a list of up to 100 events in one request."""
    headers: Dict[str, str]
    """Up to 10 headers for every request to the endpoint, such as ``{"DD-API-KEY": "…"}``. Kept encrypted."""
    streams: List[str]
    """Get the events of email in these streams only. Leave out for every stream; events about anything
    else are not affected."""


class UpdateWebhookParams(TypedDict, total=False):
    url: str
    description: str
    subscribed_events: List[SubscribedEvent]
    is_active: bool
    batch: bool
    headers: Dict[str, Optional[str]]
    """Headers to add or replace, by name; ``None`` removes one. The others stay. A ``url`` with
    another host needs every value again."""
    streams: List[str]
    """An empty list is every stream."""


class WebhookDelivery(TypedDict, total=False):
    id: str
    webhook_id: str
    workspace_id: str
    url: str
    event_type: str
    payload: str
    """The event's JSON, as a string. An endpoint with ``batch`` got it in a list with others."""
    signature: str
    response_status: int
    attempt_count: int
    status: Literal["pending", "delivered", "failed"]
    next_attempt_at: str
    last_error: str
    created_at: str


class WebhookEvent(TypedDict):
    """The JSON body Postilon posts to a webhook endpoint; one with ``batch`` gets a list of them. ``data`` depends on ``type``: an email
    event carries ``email_id``, ``recipient``, ``status`` and ``stream``; ``email.received`` carries the
    received email (``inbound_id``, ``text``, ``html``, ``attachments``, ``auth``, ``spam`` …);
    ``contact.*``, ``domain.*`` and ``suppression.*`` carry the ``Contact``, ``Domain`` or ``Suppression``
    (as it was, for a deletion); ``credits.low`` carries ``credit_balance`` and ``auto_recharge_limited``;
    ``quota.low`` the ``plan``, its ``emails``, ``used``, ``resets_at`` and ``credit_balance``; an ``inbox.*`` event carries an ``InboxEventData``."""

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
        "assignee_email": str,
        "previous_assignee_email": Optional[str],
        "assigned_by_email": Optional[str],
        "draft_id": str,
        "draft": "InboxDraft",
    },
    total=False,
)
"""The ``data`` of an ``inbox.*`` event: ``cast(InboxEventData, event["data"])``. Each has ``source``
(``system`` for mail received and sent) and ``inbox_id``; ``inbox.created`` and ``inbox.updated`` add
``inbox``. Thread events add ``thread_id`` and ``thread`` (as ``inboxes.get_thread`` returns it right
after the change), and then: ``inbox.thread.created``, ``inbox.email.received`` and ``inbox.email.sent``
``email_id`` and ``email``; ``inbox.thread.folder.updated`` the folders ``from`` and ``to``;
``inbox.thread.read.updated`` ``read``; ``inbox.thread.labels.updated`` the labels ``added`` and
``removed``; ``inbox.thread.assigned`` ``assignee_email``, ``previous_assignee_email`` and
``assigned_by_email`` (``None`` for an API key); ``inbox.thread.unassigned``
``previous_assignee_email``. Draft events have ``draft_id`` and, but for ``inbox.draft.deleted``,
``draft`` without its ``html`` and ``text``; ``inbox.draft.sent`` adds ``email_id``."""


# Analytics


class AnalyticsCounts(TypedDict):
    """``sent`` counts emails by the day they were created; the others by the day it happened,
    once per email."""

    sent: int
    delivered: int
    opened: int
    machine_opened: int
    """Of ``opened``, those only loaded by the email app itself."""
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


class ProviderAnalytics(TypedDict):
    provider: Literal["gmail", "outlook", "yahoo", "icloud", "other"]
    """Company domains at Google Workspace count as ``gmail``, those at Microsoft 365 as ``outlook``."""
    recipients: int
    """Cc and Bcc included; emails that were not sent do not count."""
    delivered: int
    bounced: int
    opened: int
    complained: int
    rates: Dict[str, float]
    """``delivered``, ``bounced``, ``opened`` and ``complained`` in percent of ``recipients``."""


class TagAnalytics(TypedDict):
    """An email counts under each of its tags; the tags Postilon gives broadcasts and automations
    are left out."""

    name: str
    value: str
    emails: int
    delivered: int
    bounced: int
    opened: int
    clicked: int
    complained: int
    rates: Dict[str, float]
    """``delivered``, ``bounced``, ``opened``, ``clicked`` and ``complained`` in percent of ``emails``."""


class TemplateAnalytics(TypedDict):
    template_id: str
    name: str
    """Empty when the template was deleted."""
    emails: int
    delivered: int
    bounced: int
    opened: int
    clicked: int
    complained: int
    rates: Dict[str, float]
    """``delivered``, ``bounced``, ``opened``, ``clicked`` and ``complained`` in percent of ``emails``."""


class LinkAnalytics(TypedDict):
    url: str
    """Without its query and fragment; links to unsubscribe are left out."""
    clicks: int
    emails: int
    """How many emails it was clicked in."""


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
        "providers": List[ProviderAnalytics],
        "tags": List[TagAnalytics],
        "templates": List[TemplateAnalytics],
        "links": List[LinkAnalytics],
        "bounces": BounceCounts,
    },
)
"""``GET /v1/analytics``. ``rates`` has ``delivery_rate``, ``bounce_rate`` and ``complaint_rate`` in
percent of emails sent, and ``open_rate`` and ``click_rate`` of emails delivered."""

# Workspace


class WorkspaceUsage(TypedDict):
    domains: int
    domains_limit: int
    """How many domains the plan allows; ``-1`` for no limit."""
    api_rate_limit: int
    """Requests per second the workspace may make."""
    members: int
    invited: int
    """Pending invitations."""


# API keys


ApiKeyAccess = Literal["read", "write"]
"""``write`` includes ``read``."""


class AuditLogEntry(TypedDict):
    """One change in the workspace, or one sign-in of a member."""

    id: str
    actor_type: Literal["user", "api_key", "app", "editor", "system"]
    """``editor`` is someone in the embedded template editor; ``actor_name`` is then the session's ``customer``."""
    actor_id: str
    actor_name: str
    """Empty for a person who deleted their account."""
    actor_email: str
    """People only; otherwise empty."""
    action: str
    """Such as ``api_key.created``, ``domain.deleted`` or ``account.signed_in``; new ones may be added."""
    target_id: str
    target_name: str
    detail: Dict[str, Any]
    """What changed, by the action."""
    created_at: str


class ApiKeyPermissions(TypedDict, total=False):
    """What a key with the scope ``custom`` may do; a part that is left out is closed to it."""

    emails: ApiKeyAccess
    """Emails and uploaded files. Sending, also through the SMTP relay, needs ``write``."""
    templates: ApiKeyAccess
    domains: ApiKeyAccess
    audience: ApiKeyAccess
    """Contacts, contact properties, segments, topics and signup forms."""
    broadcasts: ApiKeyAccess
    automations: ApiKeyAccess
    """Automations and custom events."""
    inboxes: ApiKeyAccess
    """Inboxes, received emails and forwarding rules."""
    webhooks: ApiKeyAccess
    """``read`` shows the endpoints' signing secrets."""
    suppressions: ApiKeyAccess
    streams: ApiKeyAccess
    analytics: ApiKeyAccess
    logs: ApiKeyAccess
    """API and SMTP logs, which hold the content of requests to every part of the API."""
    audit_log: Literal["read"]
    """The workspace's audit log. Only an Owner or Admin can give it, in the dashboard."""


class ApiKey(TypedDict, total=False):
    id: str
    workspace_id: str
    name: str
    key_prefix: str
    """The key's first characters, to tell it apart; the secret is shown only when it is created."""
    scope: Literal["full_access", "sending_access", "custom"]
    permissions: ApiKeyPermissions
    """Set when ``scope`` is ``custom``."""
    environment: Literal["live", "test"]
    domain_id: str
    """Set: the key sends only from this domain."""
    stream: str
    """Set: the key sends only in this stream."""
    ip_allowlist: List[str]
    """Set: the key works only from these IPv4 addresses and ranges, in CIDR notation."""
    last_used_at: str
    expires_at: str
    paused_at: str
    """Set while the key is refused until it is resumed."""
    revoked_at: str
    status: Literal["active", "paused", "revoked", "expired"]
    created_at: str


class _CreateApiKeyRequired(TypedDict):
    name: str


class CreateApiKeyParams(_CreateApiKeyRequired, total=False):
    scope: Literal["full_access", "sending_access", "custom"]
    """Defaults to ``full_access``; ``sending_access`` can only call ``/v1/emails``, ``custom`` only what ``permissions`` allow."""
    permissions: ApiKeyPermissions
    """Required when ``scope`` is ``custom``, and only then."""
    environment: Literal["live", "test"]
    """Defaults to ``live``."""
    expires_in_days: int
    """Days until the key expires, at most 3650; left out, it never expires."""
    domain_id: str
    """The key can only send from this domain."""
    stream: str
    """The key sends in this stream, and only in it."""
    ip_allowlist: List[str]
    """The key works only from these IPv4 addresses or CIDR ranges, at most 50."""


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


class Plan(TypedDict):
    """The workspace's monthly plan. Its emails are used before credits."""

    id: str
    """``free``, or a paid plan such as ``pro_30k``."""
    next: str
    """A smaller plan that starts at ``resets_at``, or an empty string."""
    ends_at: Optional[str]
    """When a canceled plan ends, or ``None``."""
    emails: int
    """The plan's emails this month: one per recipient, and one more for each MB of attachments above the first."""
    used: int
    resets_at: Optional[str]
    """When the next month starts, ``None`` without emails. Unused emails do not carry over."""
    unpaid_since: Optional[str]
    """Since when the renewal could not be charged, or ``None``. The emails stop 3 days later."""


class Credits(TypedDict):
    plan: Plan
    credit_balance: int
    """Credits for emails beyond the plan's."""
    next_expiry: Optional[CreditExpiry]
    """The next unused credits to expire (credits last 90 days), or ``None``."""
    live_sent_24h: int
    """Live recipients sent in the last 24 hours."""
    monthly_usage: List[MonthUsage]
    """Emails used per month, the plan's and credits, the last 12 months with any use, newest first."""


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
    language: str
    """A language tag such as ``id`` or ``pt-BR``, which chooses the translation of a broadcast or automation
    email; empty when not known."""
    unsubscribed: bool
    """True stops every broadcast to the contact; transactional email is not affected."""
    properties: Dict[str, PropertyValue]
    created_at: str
    updated_at: str
    last_opened_at: Optional[str]
    """When the contact last opened a broadcast or automation email, to the hour; opens by the email app
    itself don't count."""
    last_clicked_at: Optional[str]
    """When the contact last clicked in a broadcast or automation email, to the hour."""


class SegmentRef(TypedDict):
    id: str


class TopicChoice(TypedDict):
    id: str
    subscription: Subscription


class Consent(TypedDict, total=False):
    """What you know about how a contact agreed to your email. Give ``place``, ``text`` or both."""

    place: str
    """Where the person agreed, such as ``Checkout page``: at most 200 characters."""
    text: str
    """The words they agreed to: at most 2,000 characters."""
    given_at: str
    """When, as an RFC 3339 time, if not now."""


class UpdateContactParams(TypedDict, total=False):
    """Only the fields named change. ``properties`` are merged; a ``None`` value removes one."""

    first_name: str
    last_name: str
    language: str
    """A language tag such as ``id`` or ``pt-BR``; empty removes it."""
    unsubscribed: bool
    properties: Dict[str, Optional[PropertyValue]]
    segments: List[SegmentRef]
    """Segments to add the contact to."""
    topics: List[TopicChoice]
    consent: Consent
    """How the person agreed, kept in the contact's consent records (``contacts.list_consents``)."""


class CreateContactParams(UpdateContactParams):
    email: str
    """Required: one contact per address, kept in lower case."""


class ContactTopic(TypedDict):
    """A contact's subscription to one topic."""

    id: str
    name: str
    description: str
    subscription: Subscription


class ContactConsent(TypedDict, total=False):
    """One change of a contact's subscriptions: how it came to get your marketing email, or stopped."""

    subscription: Subscription
    topic_id: Optional[str]
    """The topic; ``None`` for marketing email as a whole (the contact's ``unsubscribed``)."""
    topic_name: Optional[str]
    """The topic's name at the time."""
    source: Literal[
        "api", "dashboard", "import", "form", "form_confirmed", "automation", "preference_page", "unsubscribe_page", "one_click"
    ]
    """``form_confirmed`` is a signup confirmed by email, ``one_click`` the unsubscribe button of the person's mail app."""
    source_id: str
    """The ID of the API key, user, import, form, automation or email."""
    consent: Consent
    """As given with the request; absent without one."""
    created_at: str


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
    conditions: Optional[Dict[str, Any]]
    """The conditions of a dynamic segment; ``None`` for one filled by hand."""
    created_at: str


class UpdateSegmentParams(TypedDict, total=False):
    name: str
    """1 to 100 characters."""
    conditions: Dict[str, Any]
    """Who is in a dynamic segment: ``{"type": "rule", "field": "contact.properties.plan", "operator": "eq",
    "value": "pro"}``, or ``{"type": "and" | "or", "rules": [...]}``. A segment filled by hand takes none."""


class _SegmentRequired(TypedDict):
    name: str
    """1 to 100 characters."""


class SegmentParams(_SegmentRequired, total=False):
    conditions: Dict[str, Any]
    """Makes the segment dynamic, as in ``UpdateSegmentParams``: it holds the contacts that meet them."""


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


class _FormFieldRequired(TypedDict):
    key: str
    """``email`` (every form has it), ``first_name``, ``last_name`` or a contact property's key."""


class FormField(_FormFieldRequired, total=False):
    label: str
    type: Literal["string", "number", "boolean"]
    """Set by the API."""
    required: bool


class FormTurnstile(TypedDict, total=False):
    """Your own Cloudflare Turnstile widget, as the form's captcha. An empty ``site_key`` turns it off."""

    site_key: str
    secret_key: str
    """Only sent, never returned."""


_FormConfirmationFrom = TypedDict("_FormConfirmationFrom", {"from": str}, total=False)


class FormConfirmation(_FormConfirmationFrom, total=False):
    """The email that asks someone to confirm their signup, and what the form says meanwhile. ``from``
    is an address on a verified domain."""

    template_id: str
    """A published template, by ID or alias, to send instead of the texts below; it has the link as
    ``{{confirm_url}}``."""
    subject: str
    text: str
    button_label: str
    pending_message: str


class FormPageItem(TypedDict, total=False):
    """One entry of a ``features`` or ``faq`` section."""

    title: str
    text: str


class FormPageSection(TypedDict, total=False):
    """A part of a landing page, below the form. Texts are plain, never HTML."""

    type: Literal["text", "image", "features", "faq", "quote"]
    title: str
    """Of a ``quote``, who said it."""
    text: str
    """Of an ``image``, what it shows."""
    image_url: str
    items: List[FormPageItem]
    """Only for ``features`` and ``faq``; at most 20."""


class FormPageLink(TypedDict):
    label: str
    url: str


class FormPage(TypedDict, total=False):
    """What surrounds the form on its page: a landing page once it has an image or a section."""

    image_url: str
    """Shown next to the form, and in link previews."""
    sections: List[FormPageSection]
    """At most 20; replaced whole."""
    links: List[FormPageLink]
    """At the foot of the page, at most 10; replaced whole."""
    meta_description: str
    indexed: bool
    """Whether search engines may show the page; only on your own domain."""


class _FormFields(TypedDict, total=False):
    status: Literal["active", "paused"]
    title: str
    description: str
    fields: List[FormField]
    """Replaces every field; the email address is added when it is left out."""
    button_label: str
    success_message: str
    redirect_url: str
    segment_ids: List[str]
    """Segments filled by hand."""
    topic_ids: List[str]
    double_opt_in: bool
    """Defaults to ``True``, which needs ``confirmation["from"]`` while the form is active."""
    check_addresses: bool
    """Refuse temporary addresses, and domains that cannot receive email. Defaults to ``True``."""
    turnstile: FormTurnstile
    domain: str
    """A domain of yours with an active tracking subdomain, to show the form there. Empty for Postilon's address."""
    confirmation: FormConfirmation
    page: FormPage


class UpdateFormParams(_FormFields, total=False):
    name: str


class _CreateFormRequired(TypedDict):
    name: str


class CreateFormParams(_CreateFormRequired, _FormFields, total=False):
    pass


class Form(TypedDict, total=False):
    """A public page, and an address for your own HTML form, that adds people to the Audience."""

    id: str
    """``frm_…``"""
    name: str
    status: Literal["active", "paused"]
    title: str
    description: str
    fields: List[FormField]
    button_label: str
    success_message: str
    redirect_url: str
    segment_ids: List[str]
    topic_ids: List[str]
    double_opt_in: bool
    check_addresses: bool
    turnstile: FormTurnstile
    domain: str
    """The domain whose tracking subdomain the form is on; empty for Postilon's address."""
    confirmation: FormConfirmation
    page: FormPage
    url: str
    """The form's page, which also takes its signups."""
    signups: int
    """People who signed up; with double opt-in, those who confirmed."""
    pending: int
    """Signups that wait for their confirmation; deleted after 7 days."""
    created_at: str
    updated_at: str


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


class ContactLimit(TypedDict):
    """At most ``emails`` marketing emails to a contact within ``days`` days."""

    emails: int
    """1 to 100."""
    days: int
    """1 to 30."""


class MarketingSettings(TypedDict):
    postal_address: str
    """The postal address every broadcast shows; at most 300 characters."""
    contact_limit: Optional[ContactLimit]
    """The most marketing emails, of all broadcasts and automations together, a contact gets; ``None`` for no limit."""


class UpdateMarketingSettingsParams(TypedDict, total=False):
    """A setting left out stays as it is."""

    postal_address: str
    contact_limit: Optional[ContactLimit]


# Broadcasts

BroadcastStatus = Literal["draft", "scheduled", "sending", "sent", "canceled"]


class BroadcastStats(TypedDict):
    recipients: int
    delivered: int
    opened: int
    machine_opened: int
    """Of ``opened``, those only loaded by the email app itself."""
    clicked: int
    bounced: int
    complained: int
    unsubscribed: int
    failed: int
    canceled: int
    limited: int
    """Not sent, because the contact had already got as many marketing emails as ``contact_limit`` allows."""


ABVersionLetter = Literal["a", "b", "c", "d"]

ABVersionParams = TypedDict(
    "ABVersionParams",
    {
        "from": str,
        "subject": str,
        "preview_text": str,
        "html": str,
        "text": str,
        "design": Optional[Dict[str, Any]],
    },
    total=False,
)
"""What a version of an A/B test has of its own; what is left out or empty is the same as version A's.
``from`` is another sender, on a verified domain. ``html`` and ``text`` need an unsubscribe link."""


class BroadcastABTestParams(ABVersionParams, total=False):
    """Version B of a broadcast, up to two more, and how they are tested: a sample of the segment gets
    version A (the broadcast's own sender, subject, preview text and content) or another version, in
    equal shares, and the best one goes to the rest."""

    more_versions: List[ABVersionParams]
    """Versions C and D."""
    sample_percent: int
    """10 to 100, 20 by default. 100 tests on the whole segment, without a winner."""
    metric: Literal["opened", "clicked"]
    """The winner is the version with the higher rate of this; ``opened`` by default."""
    wait_hours: int
    """From the test to choosing the winner, 1 to 72; 4 by default."""


class _BroadcastABTestStatsRequired(TypedDict):
    a: BroadcastStats
    b: BroadcastStats


class BroadcastABTestStats(_BroadcastABTestStatsRequired, total=False):
    c: BroadcastStats
    d: BroadcastStats


class ABTestResult(TypedDict):
    """Which version leads an A/B test, and how sure that is."""

    leader: ABVersionLetter
    confidence: Optional[float]
    """How unlikely it is that the lead is chance, in percent up to 99.9; ``None`` with too few emails to tell."""
    significant: bool
    """The confidence is 95 or more."""


class BroadcastABTest(BroadcastABTestParams, total=False):
    winner_at: Optional[str]
    """When the winner is chosen; ``None`` until the test is sent."""
    winner: Literal["", "a", "b", "c", "d"]
    stats: BroadcastABTestStats
    """The test's own emails; ``broadcasts.get`` only."""
    result: ABTestResult
    """On ``broadcasts.get`` once sent."""


class _ContentTranslationRequired(TypedDict):
    language: str
    """A language tag such as ``id`` or ``pt-BR``."""


class ContentTranslation(_ContentTranslationRequired, total=False):
    """A broadcast's, or an automation email's, content in another language. A contact gets the one in their
    language, else in the wider language (``pt`` for ``pt-BR``), else the main content. What is left out or
    empty is the same as in the main content."""

    subject: str
    preview_text: str
    html: str
    """With an unsubscribe link."""
    text: str
    design: Optional[Dict[str, Any]]


class BroadcastApproval(TypedDict):
    """Whether another Owner or Admin approved the broadcast in the dashboard; a change of it starts over."""

    status: Literal["needed", "requested", "approved"]
    """The broadcast can be sent once it is ``approved``."""
    requested_by: str
    """Email address; empty until then, as ``approved_by``."""
    requested_at: Optional[str]
    approved_by: str
    approved_at: Optional[str]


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
        "ab_test": Optional[BroadcastABTest],
        "translations": List[ContentTranslation],
        "best_time": bool,
        "scheduled_at": Optional[str],
        "sent_at": Optional[str],
        "recipients": int,
        "created_at": str,
        "updated_at": str,
        "stats": BroadcastStats,
        "approval": Optional[BroadcastApproval],
    },
    total=False,
)
"""A marketing email to a segment. Lists leave out the content. ``status_reason`` says why a
scheduled broadcast went back to draft unsent (``card_required``, ``contacts_over_limit`` or
``marketing_limit_reached``), or why a sent A/B test's winner did not go to the rest of the segment,
and is empty otherwise; ``stats`` is set once it was sent. ``approval`` is ``None`` unless the workspace
requires approval of broadcasts, or the broadcast got it."""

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
        "ab_test": Optional[BroadcastABTestParams],
        "translations": Optional[List[ContentTranslation]],
        "best_time": bool,
    },
    total=False,
)
"""Fields left out keep their value. ``design`` belongs to the dashboard's visual editor;
``ab_test`` replaces the whole A/B test, and ``None`` removes it. ``translations`` are up to 20 other
languages, all of them at once, and ``None`` removes them; not together with ``ab_test``. ``best_time`` sends each contact's email at
the hour they usually open email, within 24 hours of the start; not together with ``ab_test``."""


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
    """``send_email``: ``from``, ``reply_to`` (an address or a list), ``subject``, ``html`` …, and either ``ab_test``
    (a version as in ``ABVersionParams``, with ``more_versions`` and ``metric``) or ``translations``; ``delay``: ``{"duration": "3 days"}``;
    ``condition``: a rule, or ``and`` / ``or`` of rules; ``wait_for_event``: ``event_name``, optional
    ``timeout`` (``"3 days"``, at most and by default ``"30 days"``) and ``filter_rule`` (a condition on
    the event that arrives); ``add_to_segment``: ``{"segment_id": "seg_…"}``; ``contact_update``: any of
    ``first_name``, ``last_name``, ``language``, ``unsubscribed`` and ``properties``, as ``contacts.update`` takes them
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


class _AutomationExitEventRequired(TypedDict):
    event_name: str


class AutomationExitEvent(_AutomationExitEventRequired, total=False):
    """An event that ends the contact's runs early, as ``exited``."""

    filter_rule: Dict[str, Any]
    """Which events count, read as a ``wait_for_event`` step's ``filter_rule``."""


class AutomationStats(TypedDict):
    runs: int
    running: int
    completed: int
    failed: int
    canceled: int
    skipped: int
    quota_exceeded: int
    exited: int
    emails: int
    goal_reached: int
    """Runs whose contact received the goal's event while in progress, or within 30 days of their start."""


class Automation(TypedDict, total=False):
    id: str
    """``aut_…``"""
    name: str
    status: Literal["draft", "active", "paused"]
    trigger: AutomationTrigger
    steps: List[AutomationStep]
    exit_events: List[AutomationExitEvent]
    exit_condition: Optional[Dict[str, Any]]
    """Ends a contact's run early, before its next step, once the contact matches."""
    goal: Optional[AutomationExitEvent]
    """Counts the runs whose contact receives this event, without ending them."""
    activated_at: Optional[str]
    created_at: str
    updated_at: str
    stats: AutomationStats
    """Only from ``automations.get``."""
    ab_tests: List["AutomationABTest"]
    """The results of each A/B test in the steps, since its versions last changed; only from ``automations.get``."""


class AutomationABTest(TypedDict):
    key: str
    """The step's key."""
    metric: Literal["opened", "clicked"]
    stats: BroadcastABTestStats
    result: ABTestResult


class UpdateAutomationParams(TypedDict, total=False):
    """An active automation can change only its ``name``; pause it first."""

    name: str
    trigger: AutomationTrigger
    steps: List[AutomationStep]
    exit_events: List[AutomationExitEvent]
    """At most 5; ``[]`` removes them."""
    exit_condition: Optional[Dict[str, Any]]
    """Checked before each step: once the contact matches, its run ends as ``exited``. Fields start
    with ``contact.``, ``segment.``, ``topic.`` or ``event.``; ``None`` removes it."""
    goal: Optional[AutomationExitEvent]
    """The event that counts a run as having reached the goal, without ending it; ``None`` removes it."""


class CreateAutomationParams(UpdateAutomationParams, total=False):
    status: Literal["draft", "active"]
    """``active`` activates it right away; the default is ``draft``."""


RunStatus = Literal["running", "completed", "failed", "canceled", "skipped", "quota_exceeded", "exited"]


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
    language: str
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
    """Such as ``contact_deleted``, ``skip_repeats``, ``exit_event``, ``exit_condition``,
    ``marketing_limit_reached``, ``card_required`` or ``internal_error``."""
    exit_event: str
    """The exit event that ended an ``exited`` run."""
    current_step: str
    payload: Dict[str, Any]
    steps: List[RunStep]
    wait_events: Dict[str, Dict[str, Any]]
    """The payloads of the events its ``wait_for_event`` steps received, by event name."""
    goal_at: Optional[str]
    """When the contact received the automation's goal event."""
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
        "assignee_email": Optional[str],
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
    assignee_email: Optional[str]
    """The email address of an active member; ``None`` assigns the thread to nobody."""


class InboxAttachment(TypedDict, total=False):
    index: int
    """Download a received one from ``inbound.attachment(email_id, index)``."""
    filename: str
    content_type: str
    size: int
    download_url: str
    """Downloads the file without an API key until ``expires_at``, 72 hours after the event or the answer.
    Only of a received file, in webhook events."""
    expires_at: str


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
        "forwarded_email_id": str,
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


class _ForwardRequired(TypedDict):
    to: Union[str, List[str]]


class ForwardParams(_ForwardRequired, total=False):
    """``html`` or ``text`` is a note above the message. The subject defaults to ``Fwd:`` and the message's."""

    cc: Union[str, List[str]]
    bcc: Union[str, List[str]]
    subject: str
    html: str
    text: str
    attachments: List[Attachment]
    """Files besides those of the message, which are always sent."""


class DraftAttachment(TypedDict, total=False):
    id: str
    """``att_…``"""
    filename: str
    content_type: str
    size_bytes: int
    content_id: str
    """Set on an inline image, which the draft's ``html`` shows as ``cid:<content_id>``."""


class InboxDraft(TypedDict, total=False):
    """An email the inbox has not sent yet. Every member of the workspace sees it."""

    object: Literal["inbox_draft"]
    id: str
    """``drf_…``"""
    inbox_id: str
    type: Literal["reply", "standalone"]
    thread_id: Optional[str]
    reply_to_email_id: Optional[str]
    """The message of the thread a reply answers."""
    reply_all: bool
    to: List[str]
    cc: List[str]
    bcc: List[str]
    subject: str
    html: str
    text: str
    attachments: List[DraftAttachment]
    """Without their content."""
    created_at: str
    updated_at: str
    updated_by_email: Optional[str]
    """The member who changed it last; ``None`` for an API key."""


class UpdateDraftParams(TypedDict, total=False):
    """Addresses are checked when the draft is sent. ``html`` or ``text`` replaces both."""

    to: Union[str, List[str]]
    cc: Union[str, List[str]]
    bcc: Union[str, List[str]]
    subject: str
    html: str
    text: str
    reply_all: bool
    """Only for a reply."""
    expected_updated_at: str
    """The draft's ``updated_at`` as you last read it: when it was changed after that, nothing is saved
    (``409 draft_changed``)."""


class CreateDraftParams(UpdateDraftParams, total=False):
    thread_id: str
    """With ``reply_to_email_id``: the thread and the message in it that the draft answers."""
    reply_to_email_id: str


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
