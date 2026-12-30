"""Bounded, current capability discovery; inference stays with its registered tool."""

from __future__ import annotations

import json
import logging
from contextlib import contextmanager
from contextvars import ContextVar
from itertools import islice, zip_longest

from mcp_tools.models.catalog_snapshot import catalog_snapshot
from mcp_tools.tools.runtime_tool_policy import is_local_mode as is_local_mode

from .matching import query_groups, relevance
from .platform_models import platform_models

logger = logging.getLogger(__name__)


# Each list is a short search hint. describe_tool keeps the complete input schema.
MAX_ARGUMENT_NAMES = 16
MAX_ARGUMENT_LIST_BYTES = 384


def _argument_preview(names):
    """Keep whole keys in schema order without copying or encoding an unbounded list."""
    preview = []
    size = 2  # JSON brackets
    for key in islice(names, MAX_ARGUMENT_NAMES):
        if not isinstance(key, str) or len(key) > MAX_ARGUMENT_LIST_BYTES:
            break
        # ASCII JSON also bounds the UTF-8 transport and accounts for control characters.
        size += len(json.dumps(key, ensure_ascii=True)) + (2 if preview else 0)
        if size > MAX_ARGUMENT_LIST_BYTES:
            break
        preview.append(key)
    return preview


def _argument_hints(schema):
    required = schema.get("required") or []
    properties = schema.get("properties") or {}
    hints = {"required_arguments": _argument_preview(required), "arguments": _argument_preview(properties)}
    if len(hints["required_arguments"]) < len(required) or len(hints["arguments"]) < len(properties):
        hints.update(
            arguments_truncated=True,
            argument_count=len(properties),
            required_argument_count=len(required),
            next_step="Argument lists are previews. Inspect the full input schema before calling. "
                      "In Agent, use describe_tool(name).",
        )
    return hints


# The hub can serve more than one client. A web turn may expose a subset
# and the native client may shorten names. Never change the global registry.
_SESSION = ContextVar("research_search_handles", default=None)
SESSION_PAGE_BYTES = 8192


@contextmanager
def session_catalog(mapping):
    """Limit a nested LangChain lookup to tools mounted on this turn."""
    names = {tool.name: handle for handle, tool in mapping.items()}
    token = _SESSION.set(names)
    try:
        yield
    finally:
        _SESSION.reset(token)


def _session_page(result, names, offset):
    """Use the caller's handles and advance only by the complete rows returned."""
    rows = result["results"]
    for row in rows:
        if row["kind"] == "tool":
            row["name"] = names[row["name"]]
        else:
            row["tools"] = [names[t] for t in row["tools"]]

    # Match tools_agent's UTF-8 JSON. Cutting the serialized text loses the
    # cursor, whereas dropping the tail keeps every omitted row reachable.
    def fits():
        return len(json.dumps(result, ensure_ascii=False).encode("utf-8")) <= SESSION_PAGE_BYTES

    while not fits():
        if len(rows) <= 1:
            return {"success": False, "error": "Entry exceeds the preview limit. Use search_tools instead."}
        rows.pop()
        result["next_offset"] = offset + len(rows)
    return result


def available_tools():
    # Import after the hub has registered this tool to avoid a circular import.
    from mcp_tools.tools.runtime_tool_policy import filter_tools
    from mcp_tools.tools.tools_agent_hub import get_tools

    return filter_tools(get_tools())[0]


def model_cards():
    from mcp_tools.models.evolved import service as evolved

    cards, _ = evolved.catalog_cards(evolved.configured_library())
    return cards


@catalog_snapshot
def search(query="", kind="all", stage="", limit=10, offset=0, *, tool_catalog=None):
    if not isinstance(query, str) or len(query) > 200:
        return {"success": False, "error": "Use a search query of at most 200 characters."}
    if not isinstance(kind, str) or kind not in {"all", "tools", "models"}:
        return {"success": False, "error": "Choose kind: all, tools or models."}
    if not isinstance(stage, str) or len(stage) > 80:
        return {"success": False, "error": "Invalid model stage."}
    if type(limit) is not int or not 1 <= limit <= 30 or type(offset) is not int or offset < 0:
        return {"success": False, "error": "Use limit 1–30 and a nonnegative offset."}

    groups = query_groups(query)
    tool_results, model_results = [], []
    from mcp_tools.scheduler.catalog import tool_family
    from mcp_tools.tools.runtime_tool_policy import is_tool_allowed
    native = {}
    names = _SESSION.get() if tool_catalog is None else None
    if tool_catalog is None:
        native = {tool.name: tool for tool in available_tools() if names is None or tool.name in names}
        tool_catalog = [
            {"name": name, "description": tool.description, "metadata": tool.metadata,
             "model_family": tool_family(name, tool)}
            for name, tool in native.items()
        ]
    tools = {row["name"]: row for row in tool_catalog
             if row["name"] != "search_research_tools" and is_tool_allowed(row["name"])}
    for tool in tools.values() if kind != "models" else []:
        name = tool["name"]
        description = tool.get("description") or ""
        handle = names[name] if names is not None else name
        score = relevance(groups, name.replace("_", " "), name + " " + handle + " " + description)
        if score is None:
            continue
        from mcp_tools.scheduler.catalog import classify
        tool_results.append((score, name, {
            "kind": "tool",
            "model_family": tool.get("model_family") or tool_family(name, None),
            **classify(name, tool.get("metadata")),
            "name": name,
            "description": description[:600],
        }))

    platform = platform_models(query, tools) if kind != "tools" and not stage else []
    model_results.extend(platform)
    model_status = "available" if kind != "tools" else "not_requested"

    def order(item):
        return -item[0], item[1]

    tool_results.sort(key=order)
    model_results.sort(key=order)
    if groups:
        combined = sorted(tool_results + model_results, key=order)
    else:
        combined = [item for pair in zip_longest(tool_results, model_results) for item in pair if item is not None]
    total = len(combined)
    page = [item[2] for item in combined[offset:offset + limit]]
    # Keep the existing argument hints on the returned page. Other tools may
    # have large schemas, and their contracts are irrelevant to this response.
    for row in page:
        if row["kind"] == "tool":
            name = row["name"]
            schema = native[name].tool_call_schema.model_json_schema() if name in native else tools[name]["parameters"]
            row.update(_argument_hints(schema))
    result = {
        "success": True,
        "query": query,
        "kind": kind,
        "results": page,
        "matching_results": total,
        "matching_tools": len(tool_results),
        "matching_models": len(model_results),
        "available_tools": len(tools),
        "indexed_models": len(platform_models("", tools)) if kind != "tools" else 0,
        "model_stages": {},
        "model_catalog_status": model_status,
        "next_offset": offset + limit if offset + limit < total else None,
        "model_usage": "Describe the selected entry and follow its input contract. Preserve supplied record IDs and values. RSI cases are downloadable repositories in RSI Plaza, not callable tools. Ask for missing inputs. Published protein models are callable scientific tools, separate from the chat language-model selector.",
    }
    return _session_page(result, names, offset) if names is not None else result
