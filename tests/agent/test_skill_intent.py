"""Intent tests exercise the guide directory only, never executable tools."""
import pytest

from agent import skills


@pytest.fixture
def directory(monkeypatch):
    rows = [
        ("bgpt-paper-search", "Search scientific papers with a separate service."),
        ("paper-lookup", "Find papers in PubMed and open archives."),
        ("pubmed", "Use PubMed for abstracts."),
        ("openalex", "Metadata for scholarly works and citations."),
        ("database-lookup", "Query a public database."),
        ("archive_database", "Query one specific database."),
        ("citation-management", "Validate references for academic publications."),
        ("literature-review", "A systematic literature review."),
        ("scientific-writing", "Draft manuscripts."),
        ("nature_polishing", "Editing a manuscript."),
        ("nature_figure", "Draw scientific figures."),
        ("peer-review", "Read a manuscript and write peer feedback."),
        ("graphing_extra", "A separate optional package."),
    ]
    monkeypatch.setattr(skills, "get_skills_metadata",
                        lambda: [{"skill_id": k, "description": v} for k, v in rows])
    monkeypatch.setattr(skills, "get_skill_content", lambda *_: pytest.fail("loaded body"))
    return rows


@pytest.mark.parametrize("q,key", [
    ("系统综述", "literature-review"),
    ("管理参考文献", "citation-management"),
    ("帮我找一篇论文", "paper-lookup"),
    ("论文写作", "scientific-writing"),
    ("润色论文", "nature_polishing"),
    ("数据库检索", "database-lookup"),
    ("帮我画一张图", "nature_figure"),
    ("从 PubMed 查文献", "pubmed"),
    ("查找 OpenAlex 中的文献", "openalex"),
    ("请查找 PubMed 的论文", "pubmed"),
    ("find research articles", "paper-lookup"),
    ("format references", "citation-management"),
    ("make a figure", "nature_figure"),
    ("check citations", "citation-management"),
    ("search literature", "paper-lookup"),
    ("peer review", "peer-review"),
    ("graphing_extra", "graphing_extra"),
])
def test_bilingual_intent(directory, q, key):
    page = skills.build_list_skills_response(q)
    assert page["available_ids"][:1] == [key]
    assert skills.build_list_skills_response(q + " qz_unavailable_347")["total"] == 0


@pytest.mark.parametrize("q", ["请帮我", "?!", "what can you do", "Europe PMC", "review_xyz", "我想查数据库xyzzz"])
def test_miss_does_not_dump_the_catalog_or_invent_a_guide(directory, q):
    result = skills.build_list_skills_response(q)
    assert result["success"] and result["total"] == 0 and result["items"] == []
    assert result["available_ids"] == [] and result["next_offset"] is None
    assert "tool" in result["next_step"] and "guide" in result["next_step"]


def test_unfiltered_browse_and_id_priority(directory):
    assert skills.build_list_skills_response(" ")["total"] == len(directory)
    for name, _ in directory:
        assert skills.build_list_skills_response(name.upper())["available_ids"][0] == name


@pytest.mark.parametrize("q", ["protein", "proteins", "蛋白质", "查找蛋白"])
def test_topic_only_search_requires_metadata_matches(directory, q):
    directory.extend((f"topic_{i}", "Protein archive") for i in range(5))
    page = skills.build_list_skills_response(q, limit=2)
    assert page["total"] == 5 and page["next_offset"] == 2
    assert page["available_ids"] == ["topic_0", "topic_1"]
    assert skills.build_list_skills_response(q + " qz_unavailable_347")["total"] == 0
