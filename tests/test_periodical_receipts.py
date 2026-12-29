"""Offline checks of the public receipt and legacy list for each citation source."""

import importlib.util
import json
import sys
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import requests

ROOT = Path(__file__).resolve().parents[1] / "mcp_tools/tools/search/deepsearch"
DETAIL = "private-query-details"
ROW = {
    "title": "Museum catalogues",
    "date": "2005-01-16",
    "authors": "A. Smith; B. Lee",
    "abstract": "Indexes of illustrated books.",
    "doi": "10.0000/Archive",
    "version": "2",
}


def load(name):
    # Skip the optional integrations imported by the package initializer.
    spec = importlib.util.spec_from_file_location("_periodical." + name, ROOT / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


with patch.dict(sys.modules, {"_periodical.response_utils": load("response_utils")}):
    preprints = load("biorxiv_search")
    index = load("pubmed_search")


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Unmocked HTTP request")

    monkeypatch.setattr(requests.Session, "request", forbidden)


def response(body):
    result = Mock(status_code=200)
    result.json.return_value = body
    return result


def unpack(text, source="biorxiv"):
    outer = json.loads(text)
    assert outer["status"] == "success"
    assert outer["execution_context"]["source"] == source
    body = json.loads(outer["content"])
    assert body["count"] == len(body["results"])
    return body


def check_failure(text, capsys):
    outer = json.loads(text)
    assert outer["status"] == "error"
    assert outer["error"]["type"] == "QueryError"
    assert outer["file_info"] is None and "content" not in outer
    assert DETAIL not in text
    captured = capsys.readouterr()
    assert not captured.out and not captured.err


@pytest.mark.parametrize("kind", ["timeout", "connection", "403", "429", "503", "json"])
def test_preprint_request_failure_is_not_a_miss(kind, monkeypatch, capsys):
    get = Mock(return_value=response({"collection": []}))
    if kind == "timeout":
        get.side_effect = requests.Timeout(DETAIL)
    elif kind == "connection":
        get.side_effect = requests.ConnectionError(DETAIL)
    elif kind == "json":
        get.return_value.json.side_effect = ValueError(DETAIL)
    else:
        reply = get.return_value
        reply.status_code = int(kind)
        reply.raise_for_status.side_effect = requests.HTTPError(DETAIL, response=reply)
    monkeypatch.setattr(requests, "get", get)
    check_failure(preprints.query_biorxiv("archive"), capsys)
    assert 1 <= get.call_count <= 3
    assert all(0 < call.kwargs["timeout"] <= 30 for call in get.call_args_list)
    get.reset_mock()
    assert preprints._biorxiv_search("archive") == []
    assert 1 <= get.call_count <= 3
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize(
    "body",
    [
        None,
        [],
        {},
        {"collection": None},
        {"collection": {}},
        {"collection": "[]"},
        {"collection": [], "error": DETAIL},
        {"collection": [], "errors": [DETAIL]},
        {"collection": [], "message": "Permission denied"},
        {"collection": [], "messages": [{"message": "Access denied"}]},
        {"collection": [ROW], "messages": [{"errors": [DETAIL]}]},
        {"collection": [], "status": "denied"},
        {"collection": [], "success": False},
        {"collection": [], "messages": [{"status": "error", "message": DETAIL}]},
        {"collection": [], "messages": [{"status": "ok", "count": "3"}]},
        {"collection": [], "messages": [{"status": "ok", "total": 22}]},
        {"collection": [], "messages": [{"count": -1}]},
        {"collection": [], "messages": None},
        {"collection": [ROW], "messages": [{"status": "ok"}, {"status": "unavailable"}]},
        {"collection": [ROW], "messages": [{"status": "ok", "count": "0"}]},
        {"collection": [ROW], "error": DETAIL},
        {"collection": [{}, None, "stray", {"title": "No link"}]},
        {"collection": [{**ROW, "date": DETAIL}]},
        {"collection": [{**ROW, "doi": "unknown"}]},
        {"collection": [{**ROW, "title": " "}]},
        {"collection": [{**ROW, "version": "0"}]},
    ],
)
def test_invalid_collection_is_not_citable(body, monkeypatch, capsys):
    get = Mock(return_value=response(body))
    monkeypatch.setattr(requests, "get", get)
    check_failure(preprints.query_biorxiv("archive"), capsys)
    get.assert_called_once()


@pytest.mark.parametrize("extra", [{}, {"messages": [{"status": "ok", "count": "0", "total": 0}]}])
def test_empty_preprint_collection_is_success(extra, monkeypatch):
    get = Mock(return_value=response({"collection": [], **extra}))
    monkeypatch.setattr(requests, "get", get)
    assert unpack(preprints.query_biorxiv("books")) == {"query": "books", "count": 0, "results": []}
    get.assert_called_once()


@pytest.mark.parametrize("kwargs", [{"max_results": 0}, {"max_results": -1}, {"days": 0}, {"days": -1}])
def test_reject_invalid_limits_before_request(kwargs, monkeypatch, capsys):
    get = Mock(return_value=response({"collection": []}))
    monkeypatch.setattr(requests, "get", get)
    check_failure(preprints.query_biorxiv("archive", **kwargs), capsys)
    get.assert_not_called()


def test_preserve_original_date_range_category_and_page(monkeypatch, capsys):
    class FixedTime(datetime):
        @classmethod
        def now(cls):
            return cls(2005, 1, 25)

    monkeypatch.setattr(preprints, "datetime", FixedTime)
    get = Mock(side_effect=[requests.Timeout(DETAIL), response({"collection": [ROW] * 100})])
    monkeypatch.setattr(requests, "get", get)
    result = unpack(preprints.query_biorxiv("Map Collection & Index", days=20))
    assert result["query"] == "Map Collection & Index"
    assert result["count"] == 1
    assert get.call_count == 2
    for call in get.call_args_list:
        assert call.args == (preprints.BASE_URL + "/2005-01-05/2005-01-25/0",)
        assert call.kwargs["params"] == {"category": "map_collection_&_index"}
        assert 0 < call.kwargs["timeout"] <= 30
    assert capsys.readouterr() == ("", "")


def test_first_usable_version_per_doi_and_order_before_cap(monkeypatch, capsys):
    records = [
        {**ROW, "date": DETAIL},
        {**ROW, "pmid": 12},
        {**ROW, "doi": "10.0000/ARCHIVE", "version": "3"},
        {**ROW, "doi": "10.0000/Letters", "version": 1, "pmid": "unknown"},
        {**ROW, "doi": "10.0000/Drawings"},
    ]
    get = Mock(return_value=response({"collection": records}))
    monkeypatch.setattr(requests, "get", get)
    payload = unpack(preprints.query_biorxiv("books", 2))
    first, second = payload["results"]
    assert first["doi"] == ROW["doi"] and first["pmid"] == "12"
    assert first["url"] == "https://www.biorxiv.org/content/10.0000/Archivev2"
    assert first["authors"] == ["A. Smith", "B. Lee"]
    assert first["abstract"] == ROW["abstract"]
    assert second["doi"] == "10.0000/Letters" and "pmid" not in second
    assert first["title"] == second["title"]
    assert capsys.readouterr() == ("", "")
    docs = preprints._biorxiv_search("books", 2)
    assert [d.metadata["doi"] for d in docs] == [first["doi"], second["doi"]]
    assert docs[0].metadata["published_date"] == datetime(2005, 1, 16)
    assert docs[0].page_content == ROW["abstract"]


def fake_index(monkeypatch, rows, ids=("12",)):
    requested = "".join(f"<Id>{key}</Id>" for key in ids)
    head = f"<eSearchResult><IdList>{requested}</IdList></eSearchResult>"
    body = '<PubmedArticleSet xmlns="urn:catalogue">' + rows + "</PubmedArticleSet>"
    get = Mock(side_effect=[Mock(content=xml.encode("utf8")) for xml in (head, body)])
    monkeypatch.setattr(requests, "get", get)
    return get


@pytest.mark.parametrize(
    "tag, tail, expected",
    [
        ("", '<ArticleId IdType="doi">10.0000/A</ArticleId>', "10.0000/A"),
        ('<ELocationID EIdType="doi">10.0000/B</ELocationID>', "", "10.0000/B"),
        ('<ELocationID EIdType="doi" ValidYN="N">10.0000/C</ELocationID>', "", None),
        ('<ELocationID EIdType="pii">10.0000/D</ELocationID>', "", None),
        ("", '<ArticleId IdType="other">10.0000/E</ArticleId>', None),
        ("", '<ArticleId IdType="doi">not available</ArticleId>', None),
        ("", "", None),
    ],
)
def test_index_identifiers_belong_to_cited_record_only(tag, tail, expected, monkeypatch):
    row = f"""<PubmedArticle>
        <MedlineCitation><PMID>12</PMID>
        <Article><ArticleTitle>Index of books</ArticleTitle>{tag}</Article>
        <CommentsCorrectionsList><CommentsCorrections><PMID>99</PMID>
        </CommentsCorrections></CommentsCorrectionsList></MedlineCitation>
        <PubmedData><ArticleIdList>{tail}</ArticleIdList>
        <ReferenceList><Reference><ArticleIdList><ArticleId IdType="doi">10.0000/wrong</ArticleId>
        </ArticleIdList></Reference></ReferenceList></PubmedData>
        </PubmedArticle>"""
    fake_index(monkeypatch, row)
    item, = unpack(index.query_pubmed("books"), "pubmed")["results"]
    assert item["pmid"] == "12"
    assert item["url"] == "https://pubmed.ncbi.nlm.nih.gov/12/"
    assert item.get("doi") == expected
    if not expected:
        assert "doi" not in item


def test_index_books_repeated_entries_and_requested_order(monkeypatch):
    book = """<PubmedBookArticle><BookDocument><PMID>12</PMID><Book>
        <BookTitle>Index</BookTitle></Book></BookDocument><PubmedBookData><ArticleIdList>
        <ArticleId IdType="doi">10.0000/Book</ArticleId>
        </ArticleIdList></PubmedBookData></PubmedBookArticle>"""
    rows = "".join(
        f"<PubmedArticle><PMID>{key}</PMID><ArticleTitle>Other</ArticleTitle></PubmedArticle>"
        for key in ("23", "34", "23")
    )
    get = fake_index(monkeypatch, rows + book, ("12", "23", "12"))
    first, second = index._pubmed_search("books")
    assert first.metadata["pmid"] == "12" and first.metadata["doi"] == "10.0000/Book"
    assert second.metadata["pmid"] == "23" and "doi" not in second.metadata
    assert get.call_args.kwargs["params"]["id"] == "12,23"


@pytest.mark.parametrize("value", ["0", "000", "none"])
def test_index_rejects_placeholder_identifiers_before_fetch(value, monkeypatch, capsys):
    get = fake_index(monkeypatch, "", (value,))
    check_failure(index.query_pubmed("books"), capsys)
    get.assert_called_once()


@pytest.mark.parametrize("fault", [{"success": False}, {"error": DETAIL}, {"status": "failed"},
                                   {"errors": [DETAIL]}, {"message": "Permission denied"}])
def test_discard_explicitly_failed_rows_but_keep_valid_records(fault, monkeypatch, capsys):
    bad = {**ROW, "title": "Stale record", **fault}
    get = Mock(side_effect=[
        response({"collection": [bad]}),
        response({"collection": [bad, ROW]}),
    ])
    monkeypatch.setattr(requests, "get", get)
    check_failure(preprints.query_biorxiv("books"), capsys)
    row, = unpack(preprints.query_biorxiv("books"))["results"]
    assert row["title"] == ROW["title"]


def test_different_records_cannot_exceed_declared_collection_total(monkeypatch, capsys):
    data = {"collection": [ROW, {**ROW, "doi": "10.0000/other"}],
            "messages": [{"count": 1, "total": 1, "status": "ok"}]}
    monkeypatch.setattr(requests, "get", Mock(return_value=response(data)))
    check_failure(preprints.query_biorxiv("books"), capsys)


def test_unambiguous_book_identifier_never_taken_from_nested_reference(monkeypatch):
    book = """<PubmedBookArticle><BookDocument><PMID>12</PMID><ArticleIdList>
        <ArticleId IdType="doi">10.0000/Book</ArticleId></ArticleIdList>
        <Book><BookTitle>Catalogue</BookTitle></Book>
        <ReferenceList><Reference><ArticleIdList>
        <ArticleId IdType="doi">10.0000/Wrong</ArticleId>
        </ArticleIdList></Reference></ReferenceList>
        </BookDocument></PubmedBookArticle>"""
    fake_index(monkeypatch, book)
    row, = unpack(index.query_pubmed("books"), "pubmed")["results"]
    assert row["pmid"] == "12" and row["doi"] == "10.0000/Book"


def test_preserve_explicit_numeric_identifier_format(monkeypatch):
    article = """<PubmedArticle><PMID>0012</PMID><ArticleTitle>Index</ArticleTitle></PubmedArticle>"""
    fake_index(monkeypatch, article, ("0012",))
    row, = unpack(index.query_pubmed("books"), "pubmed")["results"]
    assert row["pmid"] == "0012" and row["url"].endswith("/0012/")
