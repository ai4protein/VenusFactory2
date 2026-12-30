"""No network. Test public citation downloads at the file boundary."""

from copy import deepcopy
import importlib.util
import json
from pathlib import Path
from unittest.mock import Mock

import pytest


def _adapter(path):
    # Avoid importing unrelated optional packages from the database registry.
    source = Path(__file__).resolve().parents[2] / "mcp_tools/tools/database" / path
    spec = importlib.util.spec_from_file_location(source.stem, source)
    adapter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(adapter)
    return adapter


bio = _adapter("biorxiv/biorxiv_operations.py")
arxiv = _adapter("arxiv/arxiv_operations.py")
ncbi = _adapter("ncbi/ncbi_metadata.py")
DOI = "10.1101/2026.01.01.123456"
PDF = b"%PDF-1.4\n% test format only\n%%EOF\n"


def _respond(monkeypatch, adapter, *, data=None, content=b""):
    response = Mock(status_code=200, content=content, text="")
    response.json.return_value = data
    session = Mock()
    session.get.return_value = response
    monkeypatch.setattr(adapter, "_session", lambda: session)
    return session


@pytest.mark.parametrize("server", ["biorxiv", "medrxiv"])
@pytest.mark.parametrize("include", [True, False])
@pytest.mark.parametrize("versions", [(1, 2, 3, 4, 5), (2, 10, 1)])
def test_all_preprint_versions(tmp_path, monkeypatch, server, include, versions):
    entries = [dict(doi=DOI, version=str(i), title=f"Paper {i}", abstract=f"Summary {i}") for i in versions]
    original = deepcopy(entries)
    session = _respond(monkeypatch, bio, data={"collection": entries})
    result = json.loads(bio.download_biorxiv_by_doi(
        f"https://doi.org/{DOI}", tmp_path, server=server, include_abstract=include,
    ))
    assert result["status"] == "success"
    assert session.get.call_args.args[0] == f"https://api.biorxiv.org/details/{server}/{DOI}"
    path, = tmp_path.iterdir()
    doc = json.loads(path.read_text("utf-8"))
    assert [int(paper["version"]) for paper in doc["versions"]] == list(versions)
    newest = max(versions)
    assert doc["latest"] == doc["versions"][versions.index(newest)]
    assert result["biological_metadata"]["title"] == f"Paper {newest}"
    for item in doc["versions"] + [doc["latest"]]:
        if include:
            assert item["abstract"] == "Summary " + item["version"]
        else:
            assert "abstract" not in item
    assert entries == original


@pytest.mark.parametrize("data", [
    None, [], {}, {"collection": "bad"}, {"collection": [None]}, {"collection": [{}]},
    {"collection": [{"title": "Wrong record", "doi": "10.1101/other"}]},
    {"collection": [{"title": 3}]}, {"collection": [{"title": "Text", "authors": 2}]},
])
def test_invalid_details_preserve_existing_file(tmp_path, monkeypatch, data):
    _respond(monkeypatch, bio, data=data)
    target = tmp_path / ("biorxiv_" + DOI.replace("/", "_") + ".json")
    target.write_bytes(b"prior")
    result = json.loads(bio.download_biorxiv_by_doi(DOI, tmp_path))
    assert result["status"] == "error"
    assert target.read_bytes() == b"prior"


def test_empty_preprint_result_has_no_file(tmp_path, monkeypatch):
    _respond(monkeypatch, bio, data={"collection": []})
    result = json.loads(bio.download_biorxiv_by_doi(DOI, tmp_path))
    assert result["error"]["type"] == "NotFound"
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("query,identifier", [
    (" arXiv:astro-ph/0101001v2 ", "astro-ph/0101001v2"),
    ("astro-ph/0101001", "astro-ph/0101001"),
    ("arxiv:quant-ph/0101002", "quant-ph/0101002"),
    ("arXiv: 2106.04559v2", "2106.04559v2"),
    ("2106.04559", "2106.04559"),
    ("ARXIV:0704.0001", "0704.0001"),
    ("arXiv:math.GT/0309136", "math.GT/0309136"),
])
def test_arxiv_identifier_and_version(tmp_path, monkeypatch, query, identifier):
    session = _respond(monkeypatch, arxiv, content=PDF)
    result = json.loads(arxiv.download_arxiv_paper_by_id(query, tmp_path))
    assert result["biological_metadata"]["arxiv_id"] == identifier
    assert session.get.call_args.args[0] == f"https://arxiv.org/pdf/{identifier}.pdf"
    assert (tmp_path / ("arxiv_" + identifier.replace("/", "_") + ".pdf")).read_bytes() == PDF


@pytest.mark.parametrize("query", ["", "arXiv:", "arXiv:arXiv:0000.0000", "foo", "2106.04559v", "2106.04559.pdf?ref=1"])
def test_arxiv_bad_id_never_fetches(tmp_path, monkeypatch, query):
    session = _respond(monkeypatch, arxiv, content=PDF)
    result = json.loads(arxiv.download_arxiv_paper_by_id(query, tmp_path))
    assert result["error"]["type"] == "ValidationError"
    session.get.assert_not_called()
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("body", [b"<!doctype html>", b"%PDF", b"%PDF-1.7\npartial"])
def test_partial_pdf_preserves_existing_file(tmp_path, monkeypatch, body):
    _respond(monkeypatch, arxiv, content=body)
    target = tmp_path / "arxiv_2106.04559.pdf"
    target.write_bytes(b"prior")
    result = json.loads(arxiv.download_arxiv_paper_by_id("2106.04559", tmp_path))
    assert result["error"]["type"] == "DownloadError"
    assert target.read_bytes() == b"prior"


def _article(pmid="123", title="Error in measurement"):
    return (f"<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>{pmid}</PMID>"
            f"<Article><ArticleTitle>{title}</ArticleTitle></Article></MedlineCitation>"
            "</PubmedArticle></PubmedArticleSet>")


def _metadata(monkeypatch, xml):
    response = Mock(status_code=200, text=xml, content=xml.encode())
    monkeypatch.setattr(ncbi.requests, "get", Mock(return_value=response))
    monkeypatch.setattr(ncbi.time, "sleep", lambda seconds: None)
    return ncbi.query_ncbi_meta("123", db="pubmed", rettype="abstract")


@pytest.mark.parametrize("title", ["Error in annotation", "Résumé and <i>error</i>", "Standard Error"])
def test_pubmed_literal_error_in_title_is_valid(monkeypatch, title):
    xml = _article(title=title)
    assert _metadata(monkeypatch, xml) == xml


@pytest.mark.parametrize("xml", [
    "", "<html>Not available</html>", "<ERROR>unknown id</ERROR>", "<PubmedArticleSet/>",
    "<PubmedArticleSet>", "<PubmedArticleSet><ERROR>Not found</ERROR></PubmedArticleSet>",
    _article(pmid="456", title="Other record"), _article(title="  "),
])
def test_invalid_pubmed_xml_is_not_a_record(monkeypatch, xml):
    assert json.loads(_metadata(monkeypatch, xml))["success"] is False


def test_pubmed_book_title_and_batched_ids():
    book = ("<PubmedBookArticle><BookDocument><PMID>4</PMID><Book><BookTitle>Book</BookTitle>"
            "</Book></BookDocument></PubmedBookArticle>")
    xml = _article().replace("</PubmedArticleSet>", book + "</PubmedArticleSet>")
    assert ncbi._pubmed_record(xml, "4, 123")
    assert not ncbi._pubmed_record(xml, "123")
    assert not ncbi._pubmed_record(xml, "4,123,6")
    assert not ncbi._pubmed_record(xml.replace(book, book * 2), "4,123")


def test_unnumbered_versions_preserve_api_order(tmp_path, monkeypatch):
    collection = [{"title": "Old"}, {"title": "New"}]
    _respond(monkeypatch, bio, data={"collection": collection})
    result = json.loads(bio.download_biorxiv_by_doi(DOI, tmp_path))
    assert result["biological_metadata"]["title"] == "New"
    path, = tmp_path.iterdir()
    doc = json.loads(path.read_bytes())
    assert doc["versions"] == collection and doc["latest"] == collection[-1]
