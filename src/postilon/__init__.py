"""Python client for the Postilon transactional email API (https://postilon.com/docs)."""

from ._client import Domains, Emails, Files, Inbound, Postilon, Streams, Suppressions, Templates, Webhooks
from ._errors import PostilonError
from ._signature import verify_webhook_signature

__version__ = "1.1.0"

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
    "__version__",
]
