"""Python client for the Postilon transactional email API (https://postilon.com/docs)."""

from ._client import (
    Analytics,
    Automations,
    Broadcasts,
    ContactProperties,
    Contacts,
    Domains,
    Emails,
    Events,
    Files,
    Inboxes,
    Inbound,
    Marketing,
    Postilon,
    Segments,
    Streams,
    Suppressions,
    Templates,
    Topics,
    Webhooks,
)
from ._errors import PostilonError
from ._signature import verify_webhook_signature

__version__ = "1.2.0"

__all__ = [
    "Postilon",
    "PostilonError",
    "verify_webhook_signature",
    "Emails",
    "Domains",
    "Templates",
    "Files",
    "Suppressions",
    "Webhooks",
    "Inbound",
    "Streams",
    "Analytics",
    "Contacts",
    "ContactProperties",
    "Segments",
    "Topics",
    "Marketing",
    "Broadcasts",
    "Automations",
    "Events",
    "Inboxes",
    "__version__",
]
