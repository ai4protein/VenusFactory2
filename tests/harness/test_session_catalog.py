"""Session-scoped discovery. The inventory must fit and match the caller's tool handles."""

import asyncio
import json

import pytest
from langchain_core.tools import tool

from agent.harness import web_native_worker as worker
from mcp_tools.tools import runtime_tool_policy
from mcp_tools.tools.discovery import service
from mcp_tools.tools.discovery.tools_agent import search_research_tools_tool as finder


def entry(name):
    @tool(name, description="Data catalog " + ("资料" * 400))
    def call(record: str) -> str:
        return record
    return call


@pytest.fixture
def tools(monkeypatch):
    items = [entry("catalog_entry_" + str(i).zfill(2)) for i in range(30)]
    items.append(entry("long_catalog_handle_" + "z" * 38))
    items.append(entry("unzip_archive"))
    monkeypatch.setattr(service, "available_tools", lambda: [finder, *items])
    monkeypatch.setattr(runtime_tool_policy, "is_tool_allowed", lambda name: True)
    return items


async def run(mapping, **args):
    value = await worker.invoke_inline(finder, {"kind": "tools", **args}, "test-session", mapping)
    assert len(value.encode()) <= 8192
    result = json.loads(value)
    assert result["success"]
    return result


def test_ancillary_search_follows_the_mount_before_scoring_and_pagination(tools):
    async def exercise():
        mapping = {t.name: t for t in tools[:30]}
        offset = 0
        names = []
        pages = 0
        while offset is not None:
            result = await run(mapping, offset=offset, limit=30)
            assert result["available_tools"] == result["matching_tools"] == result["matching_results"] == 30
            current = [row["name"] for row in result["results"]]
            assert current and all(row["arguments"] == ["record"] for row in result["results"])
            names.extend(current)
            pages += 1
            offset = result["next_offset"]
            assert offset is None or offset == len(names) < 30
        assert names == sorted(mapping) and pages > 1
        denied = await run(mapping, query="unzip_archive")
        assert denied["results"] == [] and denied["next_offset"] is None
        assert (await run(mapping, offset=30))["results"] == []
        assert (await run({}))["available_tools"] == 0
        assert json.loads(await finder.ainvoke({"kind": "tools"}))["available_tools"] == len(tools)
    asyncio.run(exercise())


def test_client_names_parallel_scopes_and_aliases(tools):
    async def exercise():
        original = tools[-2]
        alias = worker.web_tool_name(original.name, "kimi-code")
        assert alias != original.name
        one, other, empty = await asyncio.gather(
            run({alias: original}, query=original.name), run({"other": tools[0]}), run({}),
        )
        assert [row["name"] for row in one["results"]] == [alias]
        assert [row["name"] for row in other["results"]] == ["other"]
        assert empty["results"] == []
        assert (await run({alias: original}, query=alias))["results"][0]["name"] == alias
    asyncio.run(exercise())


def test_current_permissions_and_explicit_mcp_catalog_are_separate(monkeypatch, tools):
    mapping = {x.name: x for x in tools}
    with service.session_catalog({tools[0].name: tools[0]}):
        assert service.search(kind="tools")["matching_tools"] == 1
        explicit = [{"name": "separate", "parameters": {}, "description": "Manual"}]
        assert service.search(kind="tools", tool_catalog=explicit)["results"][0]["name"] == "separate"
        with pytest.raises(RuntimeError):
            with service.session_catalog({}):
                assert service.search(kind="tools")["matching_tools"] == 0
                raise RuntimeError("leave this lookup")
        assert service.search(kind="tools")["matching_tools"] == 1
        monkeypatch.setattr(runtime_tool_policy, "is_tool_allowed", lambda name: name != tools[0].name)
        assert service.search(kind="tools")["matching_tools"] == 0
    assert service.search(kind="tools")["matching_tools"] == len(mapping) - 1


def test_models_only_name_an_available_handle(monkeypatch, tools):
    def lookup(query, names):
        if tools[0].name not in names:
            return []
        return [(0, "model", {"name": "example", "kind": "platform_model", "tools": [tools[0].name]})]
    monkeypatch.setattr(service, "platform_models", lookup)
    async def exercise():
        shown = await run({"mounted": tools[0]}, kind="models")
        assert shown["results"][0]["tools"] == ["mounted"]
        hidden = await run({}, kind="models")
        assert hidden["indexed_models"] == 0 and hidden["results"] == []
    asyncio.run(exercise())
