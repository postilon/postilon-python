"""Python client for the Postilon transactional email API (https://postilon.com/docs)."""

from ._client import (
    Analytics,
    ApiKeys,
    Automations,
    Broadcasts,
    ContactProperties,
    Contacts,
    Credits,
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
    Workspaces,
)
from ._errors import PostilonError
from ._signature import verify_webhook_signature

__version__ = "1.11.0"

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
    "ApiKeys",
    "Credits",
    "Workspaces",
    "__version__",
]
