"""Decode structured search responses for both citations and activity summaries."""

import json
from typing import NamedTuple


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


def _failed(data: dict) -> bool:
    return data.get("status") in ("error", "failed") or data.get("success") is False or bool(data.get("error"))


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
    metadata = row.get("metadata")
    if not isinstance(metadata, dict):
        return row
    if _failed(metadata):
        return None
    extra = {
        key: metadata[key] for key in ("title", "url", "link", "snippet")
        if key not in row and isinstance(metadata.get(key), str)
    }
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


def search_outcome(raw) -> SearchOutcome:
    """A failed request, a successful empty set and a populated set are distinct."""
    data = _decoded(raw)
    if not isinstance(data, dict) or _failed(data):
        return SearchOutcome(False, [])
    if data.get("status") == "success" and "content" in data:
        unwrapped = _extract_deepsearch_data(data)
        if unwrapped is data or _failed(unwrapped):
            return SearchOutcome(False, [])
        data = unwrapped

    count = data.get("count")
    if isinstance(count, str) and count.isascii() and count.isdecimal() and len(count) <= 20:
        count = int(count)
    if count is not None and (type(count) is not int or count < 0):
        return SearchOutcome(False, [])

    found_list = False
    for field in ("references", "results", "papers", "datasets"):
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
            return SearchOutcome(True, usable)

    # Section fallbacks have an explicit count but no attributable article list.
    sections = data.get("sections_added")
    if isinstance(sections, int) and sections > 0:
        return SearchOutcome(True, [])
    if not found_list or count not in (0, None):
        return SearchOutcome(False, [])
    return SearchOutcome(True, [])
