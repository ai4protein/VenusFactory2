"""Full task descriptions must stay within the installed documentation index."""
import json

import pytest

from agent import skills


@pytest.fixture
def directory(monkeypatch):
    labels = (
        "scientific-slides", "scientific-writing", "nature_polishing", "nature_figure",
        "citation-management", "paper-lookup", "database-lookup", "statistical-analysis",
        "statistical-power", "literature-review", "peer-review", "research-grants",
        "arxiv", "matplotlib", "pubmed", "openalex", "customindex",
    )
    rows = [dict(skill_id=k, description="Directory entry", source="scientific") for k in labels]

    def forbid(*args, **kwargs):
        pytest.fail("search accessed guide content")

    monkeypatch.setattr(skills, "get_skills_metadata", lambda: rows)
    monkeypatch.setattr(skills, "_read_skill_file", forbid)
    monkeypatch.setattr(skills, "get_skill_content", forbid)
    return rows


@pytest.mark.parametrize("query, first", [
    ("Find the paper. I know only part of its title.", "paper-lookup"),
    ("我记得文章题目的几个词，帮我找一下。", "paper-lookup"),
    ("Prepare slides for my seminar.", "scientific-slides"),
    ("对比几组研究结果，做一张适合投稿的图表。", "nature_figure"),
    ("Can you help write the abstract of my manuscript?", "scientific-writing"),
    ("帮我润色英文稿件，保留原来的术语。", "nature_polishing"),
    ("Create a BibTeX file from the DOIs", "citation-management"),
    ("Give me feedback as a peer reviewer.", "peer-review"),
    ("请给文献综述拟定纳入标准。", "literature-review"),
    ("How do we plan a statistical power calculation?", "statistical-power"),
    ("What statistical test compares these measurements?", "statistical-analysis"),
    ("请为我的基金申请列一个提纲。", "research-grants"),
    ("想查同一个条目在不同数据库的记录。", "database-lookup"),
    ("I want a Matplotlib chart with a legend", "matplotlib"),
    ("按时间查 PubMed 里的论文。", "pubmed"),
    ("Which fields does CustomIndex return for this paper?", "customindex"),
])
def test_request_maps_to_an_installed_title(directory, query, first):
    result = skills.build_list_skills_response(query)
    assert result["success"] and result["available_ids"][:1] == [first]
    assert result["skills"].splitlines() == result["available_ids"]
    assert len(json.dumps(result, ensure_ascii=False).encode()) <= 8192


@pytest.mark.parametrize("query", [
    "Find papers using GhostLookup", "Search Elsewhere for articles.",
    "帮忙查下 NotInstalled 的论文。", "从未知数据库找论文。",
    "Find papers using helper_x007", "Find papers on unknownsubject",
    "Find articles using a missing source", "Use UnavailableIndex to verify my citations",
    "How do I polish shoes?", "帮我改写小说的结尾。", "做个假期照片的幻灯片。",
    "Help me migrate my store database.", "Make a figure of a dragon.",
    "Search papers in Europe PMC", "Find papers on pubmed wordxyzz",
    "search scopus for articles", "Get me the guide for pubmed_citations",
    "Find articles at https://example.org/preprints",
])
def test_unavailable_qualifiers_and_unrelated_tasks(directory, query):
    page = skills.build_list_skills_response(query)
    assert page["success"] and not page["total"] and not page["items"]
    assert page["next_offset"] is None and "next_step" in page


def test_missing_named_guide_is_not_replaced(directory):
    directory[:] = [r for r in directory if r["skill_id"] not in {"pubmed", "peer-review"}]
    for q in ("请在 PubMed 按时间查论文。", "Prepare peer review comments on this manuscript"):
        assert not skills.build_list_skills_response(q)["available_ids"]


def test_strict_matches_take_precedence(directory):
    directory.append(dict(skill_id="specific", description="Polish English manuscript terminology"))
    r = skills.build_list_skills_response("Polish English manuscript terminology")
    assert r["available_ids"] == ["specific"]


def test_fallback_is_resumable_without_exposing_long_descriptions(directory):
    for i in range(40):
        directory.append(dict(skill_id=f"style_{i:02}_figure", description="示例"*200))
    collected = []
    offset = 0
    while offset is not None:
        r = skills.build_list_skills_response("准备期刊主图排版", limit=30, offset=offset)
        assert r["success"] and r["total"] == 41
        assert len(json.dumps(r, ensure_ascii=False).encode()) <= 8192
        assert all(len(row["description"]) <= 180 for row in r["items"])
        assert r["available_ids"] and all(i not in collected for i in r["available_ids"])
        collected.extend(r["available_ids"])
        offset = r["next_offset"]
    assert len(collected) == 41


@pytest.mark.parametrize("query", [
    "Do not use OpenAlex to search papers.",
    "Please skip the peer review.",
    "先不要整理参考文献。",
    "别再去 PubMed 检索论文。",
    "How can we grant a folder permission?",
    "Write an entry for my hiking journal.",
    "Did the restaurant reviewer like the food?",
    "Create slides from our sales data.",
    "Write an introduction for my new novel.",
    "我在研究旅游路线，帮我写一段旅行计划。",
    "搜一下公司的库存数据库。",
    "Please search our private collection for articles.",
    "Find papers indexed by notlisted before 2020.",
    "Can I look up articles through anunknownsource now?",
    "Search articles via notinstalled and print the year.",
    "帮忙从内部数据库查一下这篇文章。",
])
def test_no_suggestions_for_exclusions_or_ambiguous_words(directory, query):
    results = skills.build_list_skills_response(query)
    assert results["success"] and results["available_ids"] == []
    assert results["next_offset"] is None


@pytest.mark.parametrize("query, title", [
    ("I have a manuscript to review as a referee. Write a referee report.", "peer-review"),
    ("Outline an academic grant proposal.", "research-grants"),
    ("整理科研基金申请中的主要预算项目。", "research-grants"),
    ("写论文的讨论部分要注意什么？", "scientific-writing"),
    ("Can you proofread the journal article?", "nature_polishing"),
])
def test_academic_context_disambiguates_requests(directory, query, title):
    page = skills.build_list_skills_response(query)
    assert page["available_ids"][:1] == [title]


def test_short_queries_do_not_enter_the_fallback(directory, monkeypatch):
    def disallow(*args, **kwargs):
        pytest.fail("unexpected fallback for browsing or an exact identifier")

    monkeypatch.setattr(skills, "suggest_guides", disallow)
    assert skills.build_list_skills_response(" ")["total"] == len(directory)
    assert skills.build_list_skills_response("pubmed")["available_ids"][0] == "pubmed"
    assert not skills.build_list_skills_response("x" * 201)["success"]


def test_optional_guides_respect_the_current_directory(directory):
    query = "Prepare a peer review of this article."
    assert skills.build_list_skills_response(query)["available_ids"] == ["peer-review"]
    directory[:] = [row for row in directory if row["skill_id"] != "peer-review"]
    assert skills.build_list_skills_response(query)["available_ids"] == []
