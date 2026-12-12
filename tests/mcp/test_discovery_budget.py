"""Offline argument previews for synthetic table utilities."""
import json
from types import SimpleNamespace

import pytest

from mcp_tools.tools.discovery import service


@pytest.fixture(autouse=True)
def isolated_catalog(monkeypatch, tmp_path):
    monkeypatch.setenv("VENUS_RUNTIME_ROOT", str(tmp_path / "runtime"))
    monkeypatch.setenv("WEBUI_V2_MODE", "local")


def preview(schema):
    catalog = [{"name": "read_table", "description": "Read a table", "parameters": schema}]
    return service.search(kind="tools", tool_catalog=catalog)["results"][0]


def test_small_schemas_preserve_order_and_response_shape():
    fields = ["table", "列名", "mode"]
    required = ["mode", "table"]
    row = preview({"properties": dict.fromkeys(fields, {}), "required": required})
    assert row["arguments"] == fields and row["required_arguments"] == required
    assert not {"arguments_truncated", "argument_count", "required_argument_count", "next_step"} & row.keys()
    row = preview({})
    assert row["arguments"] == row["required_arguments"] == []


@pytest.mark.parametrize("key", ["x" * 100_000, "列" * 100, "📊" * 40, '"\\\n' * 80, "\x01" * 75])
def test_names_are_never_split_or_renamed_and_escaping_counts_towards_budget(key):
    names = ["table", key, "mode"]
    row = preview({"properties": dict.fromkeys(names, {}), "required": [key]})
    assert row["arguments"] == ["table"]
    assert row["required_arguments"] == []
    assert row["arguments_truncated"] and row["argument_count"] == 3 and row["required_argument_count"] == 1
    assert "describe_tool" in row["next_step"] and "full input schema" in row["next_step"]
    assert key not in json.dumps(row, ensure_ascii=False)


def test_item_and_byte_budgets_apply_independently_to_both_lists():
    keys = [f"label_{i}" for i in range(40)]
    row = preview({"properties": dict.fromkeys(keys, {}), "required": ["label_39"]})
    assert row["arguments"] == keys[:service.MAX_ARGUMENT_NAMES]
    assert row["required_arguments"] == ["label_39"] and row["arguments_truncated"]
    # A list with one key uses two brackets and two quotes.
    exact = "a" * (service.MAX_ARGUMENT_LIST_BYTES - 4)
    row = preview({"properties": {exact: {}}, "required": [exact, "more"]})
    assert row["arguments"] == row["required_arguments"] == [exact]
    assert row["required_argument_count"] == 2 and row["arguments_truncated"]
    for field in ("arguments", "required_arguments"):
        assert len(json.dumps(row[field])) == service.MAX_ARGUMENT_LIST_BYTES


def test_wide_schema_cannot_expand_a_page_or_change_the_invocation_contract(monkeypatch):
    from agent.harness.tool_disclosure import ToolDisclosure, ToolInspectionRequired
    from mcp_tools.tools.discovery import platform_models

    monkeypatch.setattr(platform_models, "official_cards", lambda: [])
    names = [f"column_{i:05d}" for i in range(10_000)]
    schema = {"required": names, "properties": dict.fromkeys(names, {"type": "integer"})}
    catalog = [{"name": f"table_{i:05d}", "description": "Read a table", "parameters": schema} for i in range(30)]
    page = service.search(kind="tools", tool_catalog=catalog, limit=30)
    assert len(page["results"]) == 30 and len(json.dumps(page)) < 40_000
    for row in page["results"]:
        assert row["arguments_truncated"] is True
        assert row["argument_count"] == row["required_argument_count"] == 10_000
        assert row["arguments"] == row["required_arguments"] == names[:service.MAX_ARGUMENT_NAMES]
    assert len(schema["required"]) == len(schema["properties"]) == 10_000
    tool = SimpleNamespace(**catalog[0])
    broker = ToolDisclosure({tool.name: tool}, schema=lambda t: t.parameters, allowed=lambda _: True)
    call = {"name": tool.name, "arguments": dict.fromkeys(names, 1)}
    with pytest.raises(ToolInspectionRequired):
        broker.resolve("call_tool", call)
    detail = broker.metadata("describe_tool", {"name": tool.name})
    assert detail["inputSchema"] == schema
    assert broker.resolve("call_tool", call) == (tool.name, tool, call["arguments"])


def test_ten_thousand_tools_only_load_the_selected_page(monkeypatch):
    reads = []

    class TableTool:
        metadata = {}
        description = "Read a table"

        def __init__(self, index):
            self.name = f"table_{index:05d}"

        @property
        def tool_call_schema(self):
            reads.append(self.name)
            return SimpleNamespace(model_json_schema=lambda: {"properties": {"row": {}}})

    catalog = [TableTool(i) for i in reversed(range(10_000))]
    monkeypatch.setattr(service, "available_tools", lambda: catalog)
    page = service.search(kind="tools", limit=2, offset=9997)
    assert page["matching_tools"] == page["available_tools"] == 10_000
    assert [row["name"] for row in page["results"]] == reads == ["table_09997", "table_09998"]
    assert page["next_offset"] == 9999
    last = service.search(kind="tools", limit=2, offset=page["next_offset"])
    assert [row["name"] for row in last["results"]] == ["table_09999"] and last["next_offset"] is None
    assert not service.search(kind="tools", offset=10_000)["results"]
    assert reads == ["table_09997", "table_09998", "table_09999"]
