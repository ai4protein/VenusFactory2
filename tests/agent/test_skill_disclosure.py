"""Context bounds for the public skill adapters, independent of the installed registry."""
from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from agent import skills


def size(value):
    return len(json.dumps(value, ensure_ascii=False).encode("utf-8"))


@pytest.fixture
def catalog(monkeypatch):
    rows = [
        {"skill_id": "nature_figure", "description": "Figure layout and chart design.", "source": "venusfactory"},
        {"skill_id": "literature", "description": "Search article metadata.", "source": "scientific"},
        {"skill_id": "bibliography", "description": "Citations and references.", "source": "scientific"},
        {"skill_id": "source_info", "description": "Look up a database record.", "source": "scientific"},
        {"skill_id": "nature_writing", "description": "Scientific writing.", "source": "venusfactory"},
    ]
    monkeypatch.setattr(skills, "get_skills_metadata", lambda: rows)
    skills.get_skills_metadata_string.cache_clear()
    yield rows
    skills.get_skills_metadata_string.cache_clear()


def test_index_stops_at_header_and_limits_an_unclosed_block():
    header = b"\n---\r\nname: sample\r\ndescription: short\r\n---\r\n"
    stream = io.BytesIO(header + b"BODY" * 20000)
    assert b"description: short" in skills._read_frontmatter(stream)
    assert stream.tell() == len(header)
    broken = io.BytesIO(b"---\n" + b"x" * 20000)
    assert not skills._read_frontmatter(broken)
    assert broken.tell() <= 16384


def test_only_metadata_is_requested_during_search(tmp_path, monkeypatch):
    package = tmp_path / "demo"
    package.mkdir()
    (package / "SKILL.md").write_text("---\nname: demo\n---\nHIDDEN_BODY")
    monkeypatch.setattr(skills, "_VF_SKILLS_DIR", tmp_path)
    monkeypatch.setattr(skills, "_SAS_SKILLS_DIR", tmp_path / "not-installed")
    calls = []

    def header(path, *, header_only=False):
        calls.append((path.name, header_only))
        return "---\nname: demo\ndescription: short metadata\n---"

    monkeypatch.setattr(skills, "_read_skill_file", header)
    skills.invalidate_skills_cache()
    try:
        assert skills.build_list_skills_response("demo")["available_ids"] == ["demo"]
        assert skills.build_list_skills_response("metadata")["total"] == 1
        assert calls == [("SKILL.md", True)]
    finally:
        skills.invalidate_skills_cache()


def test_short_skill_prompt_never_requests_the_index(monkeypatch):
    def unexpected():
        pytest.fail("Catalog loaded on an unprompted turn")

    skills.get_skills_catalog_for_agent.cache_clear()
    monkeypatch.setattr(skills, "get_skills_metadata", unexpected)
    text = skills.get_skills_catalog_for_agent()
    assert len(text.encode()) <= 220 and "list_skills" in text and "next_offset" in text


def test_legacy_planners_keep_only_bounded_ids(catalog):
    catalog.extend({"skill_id": "skill_%04d" % i, "description": "HIDDEN_METADATA" * 30,
                    "source": "scientific"} for i in range(2500))
    text = skills.get_skills_metadata_string()
    assert len(text.encode()) <= 6144
    assert "nature_figure" in text and "literature" in text and "list_skills" in text
    assert "HIDDEN_METADATA" not in text
    assert "skill_2499" not in text


@pytest.mark.parametrize(("query", "first"), [
    ("文献检索", "literature"), ("搜文献", "literature"), ("找论文", "literature"),
    ("数据库", "source_info"), ("绘制图表", "nature_figure"), ("写作", "nature_writing"),
    ("参考文献", "bibliography"), ("nature_figure", "nature_figure"),
])
def test_bilingual_lookup_matches_real_metadata_without_global_fallback(catalog, query, first):
    result = skills.build_list_skills_response(query)
    assert result["available_ids"][:1] == [first]
    assert 0 < result["total"] < len(catalog)
    assert skills.build_list_skills_response(query + " xyzmissing")["total"] == 0


def test_list_has_one_copy_of_each_summary_and_never_reads_selected_body(catalog, monkeypatch):
    monkeypatch.setattr(skills, "get_skill_content", lambda *a: pytest.fail("unexpected body read"))
    catalog.extend({"skill_id": "source_%04d" % i, "description": "数据🔬\n" * 90,
                    "source": "scientific"} for i in range(125))
    seen = []
    offset = 0
    while offset is not None:
        page = skills.build_list_skills_response(limit=30, offset=offset)
        assert page["success"] and size(page) <= 8192
        assert json.dumps(page).count("Figure layout and chart design.") <= 1
        seen.extend(page["available_ids"])
        assert page["next_offset"] in (None, offset + len(page["items"]))
        assert page["items"] and len(page["items"]) <= 30
        offset = page["next_offset"]
    assert seen == sorted(row["skill_id"] for row in catalog)


@pytest.fixture
def resource(monkeypatch):
    text = ["short guide"]
    monkeypatch.setattr(skills, "_package_root", lambda _: Path("demo"))
    monkeypatch.setattr(skills, "_scientific_skills_dir", lambda: None)
    monkeypatch.setattr(skills, "get_skill_content", lambda *a: text[0])
    return text


@pytest.mark.parametrize("unit", ["four", "中😀", "\"\\\n\t", "\x00", "a\r\né\u0301"])
def test_paginated_read_round_trips_exact_text_and_json_size(resource, unit):
    resource[0] = unit * 4800
    offset = 0
    pcs = []
    version = None
    for _ in range(40):
        page = skills.build_read_skill_response("demo", "references/guide.md", offset=offset, version=version)
        assert page["success"] and size(page) <= 8192
        assert page["total_chars"] == len(resource[0])
        assert page["offset"] == offset
        assert page["relative_path"] == "references/guide.md"
        assert 0 < len(page["content"]) <= 6000
        assert version in (None, page["version"])
        version = page["version"]
        pcs.append(page["content"])
        if page["next_offset"] is None:
            break
        assert page["next_offset"] == offset + len(pcs[-1])
        offset = page["next_offset"]
    assert "".join(pcs) == resource[0]


def test_changes_and_out_of_range_offsets_do_not_silently_join_different_guides(resource):
    first = skills.build_read_skill_response("demo", limit=3)
    assert first["content"] == "sho" and first["next_offset"] == 3
    assert not skills.build_read_skill_response("demo", offset=20)["success"]
    resource[0] = "new version"
    stale = skills.build_read_skill_response("demo", offset=3, version=first["version"])
    assert not stale["success"] and "content" not in stale and "restart" in stale["error"].lower()
    resource[0] = ""
    empty = skills.build_read_skill_response("demo")
    assert empty["content"] == "" and empty["next_offset"] is None


@pytest.mark.parametrize("kwargs", [
    {"offset": -1}, {"offset": True}, {"limit": False}, {"limit": 6001}, {"limit": 0},
    {"limit": 2.5}, {"offset": "0"}, {"version": 10}, {"relative_path": "a" * 20000},
])
def test_malformed_page_arguments_are_rejected_before_io(monkeypatch, kwargs):
    monkeypatch.setattr(skills, "_package_root", lambda *a: pytest.fail("touched registry"))
    resp = skills.build_read_skill_response("demo", **kwargs)
    assert not resp["success"] and size(resp) < 500
