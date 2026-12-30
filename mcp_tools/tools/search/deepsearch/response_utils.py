import json
import math
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Dict

try:
    from mcp_tools.tools.database._responses import error_response as error_response
except ModuleNotFoundError as exc:
    if exc.name != "mcp_tools":
        raise
    # Direct file loaders do not always put the repository on sys.path.
    from pathlib import Path
    from runpy import run_path

    _responses = Path(__file__).resolve().parents[2] / "database" / "_responses.py"
    error_response = run_path(str(_responses))["error_response"]


def retry_after_seconds(value: str | None) -> int | None:
    """Parse a Retry-After for manual requests. Remember at most one day."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    if value.isascii() and value.isdigit():
        digits = value.lstrip("0") or "0"
        return min(int(digits), 86400) if len(digits) <= 5 else 86400
    if len(value) > 64:
        return None
    try:
        when = parsedate_to_datetime(value)
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        return min(86400, max(0, math.ceil((when - datetime.now(timezone.utc)).total_seconds())))
    except (ValueError, TypeError, OverflowError):
        return None


def element_text(element):
    """Retain text before, inside and after inline XML formatting."""
    if element is None:
        return ""
    return " ".join("".join(element.itertext()).split())


def query_success_response(
    content: str,
    query_time_ms: int = 0,
    source: str = "unknown",
) -> str:
    """Build JSON for query success: status, content, execution_context."""
    out: Dict[str, Any] = {
        "status": "success",
        "content": content,
        "execution_context": {"query_time_ms": query_time_ms, "source": source},
    }
    return json.dumps(out, ensure_ascii=False)
