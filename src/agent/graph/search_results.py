"""Decode structured search responses for both citations and activity summaries."""

import json
from typing import NamedTuple

from mcp_tools.tools.search.provider_status import provider_failed as _failed


class SearchOutcome(NamedTuple):
    ok: bool
    items: list


def _decoded(value):
    if not isinstance(value, str):
        return value
    try:
        return json.loads(value)
    except (ValueError, RecursionError):
        return None


def _extract_deepsearch_data(data: dict) -> dict:
    """Keep the original helper available to users of chat_agent_utils."""
    if not isinstance(data, dict):
        return data
    if _failed(data):
        return {"success": False, "error": data.get("error", {})}
    if data.get("status") == "success" and "content" in data:
        nested = _decoded(data["content"])
        if isinstance(nested, dict):
            return nested
    return data


def _normalize_row(row):
    """Expose titles and URLs from document-style search receipts."""
    if not isinstance(row, dict):
        return row
    # Skip an unreadable field instead of losing unrelated results during formatting.
    text = ("title", "url", "link", "snippet", "citation", "abstract", "source", "brand_name", "name")
    bad = {k for k in text if k in row and not isinstance(row[k], str)}
    bad.update(k for k in ("author", "authors") if k in row and not isinstance(row[k], (str, list)))
    if bad:
        row = {k: v for k, v in row.items() if k not in bad}
    metadata = row.get("metadata")
    if not isinstance(metadata, dict):
        return row
    if _failed(metadata):
        return None
    extra = {
        key: metadata[key] for key in ("title", "url", "link", "snippet")
        if key not in row and isinstance(metadata.get(key), str)
    }
    for key in ("doi", "pmid"):
        value = metadata.get(key)
        if key not in row and (isinstance(value, str) or (key == "pmid" and type(value) is int)):
            extra[key] = value
    return {**row, **extra} if extra else row


def _has_record(row) -> bool:
    if isinstance(row, str):
        return bool(row.strip())
    if not isinstance(row, dict) or _failed(row):
        return False
    fields = (
        "title", "citation", "url", "link", "doi", "pmid", "name", "brand_name",
        "snippet", "abstract", "id",
    )
    return any(str(row.get(field) or "").strip() for field in fields)


_RESULT_FIELDS = ("references", "results", "papers", "datasets")


def confirmed_empty(raw) -> bool:
    """Require an explicit empty list before trying a different class of source.

    A successful transport can yield rows that cannot be cited. Such a response
    does not establish that the provider searched and found nothing.
    """
    data = _decoded(raw)
    if not isinstance(data, dict) or _failed(data):
        return False
    if "content" in data and data.get("status") == "success":
        content = _extract_deepsearch_data(data)
        if content is data or _failed(content):
            return False
        data = content
    if "success" in data and data["success"] is not True:
        return False
    if "status" in data and data["status"] not in ("ok", "success"):
        return False
    lists = [_decoded(data[key]) for key in _RESULT_FIELDS if key in data]
    return bool(lists) and all(rows == [] for rows in lists) and search_outcome(raw).ok


def _complete(data: dict, *, populated: bool) -> bool:
    """Some clients try several providers but return only the last result list."""
    if data.get("status") in ("partial", "incomplete"):
        return False
    if "attempts" not in data:
        return True
    attempts = data["attempts"]
    if not isinstance(attempts, list) or not attempts:
        return False
    statuses = []
    for step in attempts:
        if not isinstance(step, dict) or _failed(step) or step.get("status") not in ("empty", "completed"):
            return False
        statuses.append(step["status"])
    return ("completed" in statuses) == populated


def _can_render(row) -> bool:
    """Reject malformed text and nonfinite numbers before citation and persistence."""
    try:
        json.dumps(row, ensure_ascii=False, allow_nan=False, default=str).encode("utf-8")
    except (TypeError, ValueError, RecursionError):
        return False
    return True


def search_outcome(raw) -> SearchOutcome:
    """ok records completeness. Usable records can survive a partial search."""
    data = _decoded(raw)
    if not isinstance(data, dict) or _failed(data):
        return SearchOutcome(False, [])
    outer = data
    if data.get("status") == "success" and "content" in data:
        unwrapped = _extract_deepsearch_data(data)
        if unwrapped is data or _failed(unwrapped):
            return SearchOutcome(False, [])
        data = unwrapped

    def complete(populated: bool) -> bool:
        return _complete(outer, populated=populated) and (
            data is outer or _complete(data, populated=populated)
        )

    count = data.get("count")
    if isinstance(count, str) and count.isascii() and count.isdecimal() and len(count) <= 20:
        count = int(count)
    if count is not None and (type(count) is not int or count < 0):
        return SearchOutcome(False, [])

    found_list = False
    damaged = False
    for field in _RESULT_FIELDS:
        if field not in data:
            continue
        rows = _decoded(data[field])
        if not isinstance(rows, list):
            continue
        found_list = True
        usable = [row for row in map(_normalize_row, rows) if _has_record(row)]
        if usable:
            if count is not None and count < len(usable):
                return SearchOutcome(False, [])
            clean = [row for row in usable if _can_render(row)]
            damaged = damaged or len(clean) != len(usable)
            if clean:
                return SearchOutcome(not damaged and complete(True), clean)

    # Section fallbacks have an explicit count but no attributable article list.
    sections = data.get("sections_added")
    if damaged:
        return SearchOutcome(False, [])
    if type(sections) is int and sections > 0:
        return SearchOutcome(complete(True), [])
    if not found_list or count not in (0, None):
        return SearchOutcome(False, [])
    return SearchOutcome(complete(False), [])
