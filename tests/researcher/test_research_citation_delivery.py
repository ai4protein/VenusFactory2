"""Accepted citations must remain traceable across audit, Markdown, HTML and ZIP."""
import json
import zipfile

from backend.web_v2.report_rendering import render_report_markdown
from backend.web_v2.research_documents import cite_report, editor_audit

SOURCE = {"id": "S1", "title": "Reference", "url": "https://example.org/verified",
          "evidence_level": "annotation"}


def test_linked_citation_is_bound_only_to_saved_source_and_rendering_is_idempotent():
    text = "Measured [S1](https://example.org/unverified_(target)). Unknown [S2](elsewhere)."
    rendered = cite_report(text, [SOURCE])
    assert rendered == "Measured [S1](https://example.org/verified). Unknown [source unavailable]."
    assert cite_report(rendered, [SOURCE]) == rendered
    page = render_report_markdown(rendered)
    assert 'href="https://example.org/verified"' in page
    assert "unverified" not in page and "elsewhere" not in page


def test_image_labels_and_code_do_not_support_claims_or_gain_links():
    examples = "`[S1]`\n\n```text\n[S1] [S2]\n```"
    text = "Uncited sentence. " * 60 + "![S1](figure.png) " + examples
    audited = editor_audit(text, ["S1"], "en")
    assert not audited["has_citations"] and not audited["unknown_citations"]
    assert audited["cited_blocks"] == 0
    rendered = cite_report(text, [SOURCE])
    assert SOURCE["url"] not in rendered and "figure.png" not in rendered
    assert examples in rendered


def test_review_packet_uses_the_same_citations_as_the_delivered_report():
    from backend.web_v2.researcher.source_review import source_scope, units

    text = ("A source [S1](https://example.org/unchecked). Image ![S2](plot.png)."
            "\n\n```text\n[S3]\n\n[S4]\n```")
    doc = {"id": "fixture", "title": "Example", "text": text}
    assert list(source_scope(text, [SOURCE])) == ["S1"]
    assert [unit["citations"] for unit in units(doc, [SOURCE])] == [["S1"], []]


def test_dossier_keeps_verified_inline_citation_without_mutating_the_draft():
    from backend.web_v2.research_documents import assemble
    from backend.web_v2.research_dossier import build_dossier

    draft = "Measured value [S1](https://example.org/unchecked)."
    state = {"id": "b" * 32, "protein": {"name": "Example"}, "sources": [SOURCE],
             "chapters": [{"id": "example", "title": "Example", "source_ids": ["S1"],
                           "status": "completed", "draft": draft}],
             "status": "completed", "lang": "en", "predictions": [], "remote_services": []}
    state["report"] = assemble(state, "en")
    with build_dossier(state) as handle, zipfile.ZipFile(handle) as archive:
        report = archive.read("report.md").decode()
        assert "Measured value [S1](https://example.org/verified)." in report
        assert "unchecked" not in report
        assert any(entry["path"] == "report.md" for entry in json.loads(archive.read("manifest.json"))["files"])
    assert state["chapters"][0]["draft"] == draft
