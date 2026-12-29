"""Explicit failure markers in provider responses, independent of transport."""

import re

_FAILURES = frozenset({
    "error", "failed", "failure", "denied", "forbidden", "unauthorized",
    "unavailable", "cancelled", "canceled", "timeout", "rate_limited",
})
_MESSAGE = re.compile(
    r"^(?:(?:access|permission) denied|forbidden|unauthorized|not authorized|"
    r"too many requests|rate limit(?:ed| exceeded)?|(?:service|temporarily) unavailable|"
    r"invalid api key|error|failed)(?:$|[ .,:!-])",
    re.IGNORECASE,
)


def provider_failed(data: dict) -> bool:
    """Use control fields only. A title or snippet may discuss an error."""
    if "success" in data and data["success"] is not True:
        return True
    if any(data.get(key) for key in ("error", "errors", "errorMessage")):
        return True
    status = data.get("status")
    if isinstance(status, str) and status.strip().casefold() in _FAILURES:
        return True
    message = data.get("message")
    return isinstance(message, str) and bool(_MESSAGE.match(message.strip()))
