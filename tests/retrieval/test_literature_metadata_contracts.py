"""Offline contract tests for the bibliographic file and search adapters."""

import importlib.util
import json
import sys
from pathlib import Path
from unittest.mock import Mock, call, patch

import pytest
import requests


def load(relative_path, package=""):
    # Isolate these adapters from package initializers for optional integrations.
    path = Path(__file__).resolve().parents[2] / "mcp_tools" / "tools" / relative_path
    spec = importlib.util.spec_from_file_location(package + path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


openalex = load("database/openalex/openalex_operations.py")
arxiv = load("database/arxiv/arxiv_operations.py")
biorxiv = load("database/biorxiv/biorxiv_operations.py")
pubmed = load("database/ncbi/pubmed_abstracts.py")
queries = load("search/deepsearch/response_utils.py")
providers = [openalex, arxiv, biorxiv, pubmed]


@pytest.fixture(autouse=True)
def offline(monkeypatch, tmp_path):
    monkeypatch.setenv("VENUS_ARXIV_RATE_DIR", str(tmp_path / "arxiv"))
    def block(*args, **kwargs):
        pytest.fail("test attempted an unmocked HTTP request")

    monkeypatch.setattr(requests.Session, "request", block)
    for key in ("OPENALEX_EMAIL", "OPENALEX_API_KEY", "USER_EMAIL", "NCBI_API_KEY"):
        monkeypatch.delenv(key, raising=False)


@pytest.mark.parametrize("module", providers, ids=lambda mod: mod.__name__)
def test_session_has_provider_specific_retry_policy(module):
    with module._session() as session:
        for scheme in ("https://", "http://"):
            retry = session.adapters[scheme].max_retries
            assert retry.total == 5
            assert retry.backoff_factor == 1
            assert list(retry.status_forcelist) == [429, 500, 502, 503, 504]
            assert retry.allowed_methods == ({"GET", "POST"} if module is pubmed else {"GET"})


@pytest.mark.parametrize("module", [*providers, queries], ids=lambda mod: mod.__name__)
@pytest.mark.parametrize("hint", [None, "", "Try another index"])
def test_error_wire_format(module, hint):
    build = module.error_response if module is queries else module._error_response
    error = {"type": "ParseError", "message": "Résumé"}
    if hint:
        error["suggestion"] = hint
    expected = {"status": "error", "error": error, "file_info": None}
    assert build("ParseError", "Résumé", hint) == json.dumps(expected, ensure_ascii=False)


@pytest.mark.parametrize("module,source,limit", [
    (openalex, "OpenAlex", 1500),
    (arxiv, "arXiv", 500),
    (biorxiv, "bioRxiv API", 1500),
    (pubmed, "PubMed (E-utilities)", 1500),
])
@pytest.mark.parametrize("exists", [False, True])
def test_file_receipt(module, source, limit, exists, tmp_path, monkeypatch):
    path = tmp_path / "index.txt"
    if exists:
        path.write_bytes("é".encode())
    clean = Mock(return_value="client/index.txt")
    monkeypatch.setattr(module, "to_client_file_path", clean)
    kwargs = {"fmt": "html"} if module is arxiv else {}
    receipt = module._success_response(str(path), "é" * 1520, {"title": "Résumé"}, 15, **kwargs)
    clean.assert_called_once_with(path if exists else str(path))
    assert json.loads(receipt) == {
        "status": "success",
        "file_info": {
            "file_path": "client/index.txt", "file_name": "index.txt",
            "file_size": 2 if exists else 0, "format": kwargs.get("fmt", "json"),
        },
        "content_preview": "é" * limit,
        "biological_metadata": {"title": "Résumé"},
        "execution_context": {"elapsed_ms": 15, "source": source},
    }


def fake_session(module, monkeypatch, **kwargs):
    session = Mock()
    session.get.return_value = Mock(status_code=200, **kwargs)
    monkeypatch.setattr(module, "_session", lambda: session)
    return session


def test_openalex_page_and_id_keep_different_status_handling(tmp_path, monkeypatch):
    session = fake_session(openalex, monkeypatch, text="Missing")
    session.get.return_value.status_code = 404
    page = openalex.download_openalex_entries_by_query("works", tmp_path, "index")
    item = openalex.download_openalex_entry_by_id("works", "W1", tmp_path)
    assert json.loads(page)["error"]["type"] == "ApiError"
    assert json.loads(item)["error"]["type"] == "NotFound"
    headers = {"User-Agent": "VenusFactory2 (https://venusfactory.bio)"}
    assert session.get.call_args_list == [
        call("https://api.openalex.org/works", params={"per_page": 25, "page": 1, "search": "index"},
             timeout=30, headers=headers),
        call("https://api.openalex.org/works/W1", params={}, timeout=30, headers=headers),
    ]
    assert not list(tmp_path.iterdir())


def test_pubmed_batch_preserves_sections_and_one_request(tmp_path, monkeypatch):
    xml = """<PubmedArticleSet><PubmedArticle><PMID>1</PMID>
        <ArticleTitle>Index</ArticleTitle><Abstract>
        <AbstractText Label="A">First <i>part</i></AbstractText>
        <AbstractText>Second.</AbstractText></Abstract></PubmedArticle></PubmedArticleSet>"""
    session = fake_session(pubmed, monkeypatch, text=xml)
    path = tmp_path / "archive.json"
    result = json.loads(pubmed.download_pubmed_abstracts_by_pmids([" 1 ", "", "2"], path))
    assert result["biological_metadata"]["articles_returned"] == 1
    assert json.loads(path.read_text("utf-8"))["articles"][0]["abstract"] == "A: First part\nSecond."
    session.get.assert_called_once_with(
        f"{pubmed.EUTILS_BASE}/efetch.fcgi",
        params={"db": "pubmed", "id": "1,2", "rettype": "abstract", "retmode": "xml"},
        timeout=60,
    )


def test_preprint_latest_version(tmp_path, monkeypatch):
    session = fake_session(biorxiv, monkeypatch)
    session.get.return_value.json.return_value = {"collection": [{"title": "Old"}, {"title": "New"}]}
    result = json.loads(biorxiv.download_biorxiv_by_doi("doi:10.0/sample", tmp_path))
    assert result["biological_metadata"]["title"] == "New"
    assert result["biological_metadata"]["versions_returned"] == 2
    session.get.assert_called_once_with(
        "https://api.biorxiv.org/details/biorxiv/10.0/sample", timeout=30, headers={"Accept": "application/json"},
    )


def test_arxiv_non_pdf_is_not_written(tmp_path, monkeypatch):
    session = fake_session(arxiv, monkeypatch, content=b"wrong format")
    result = json.loads(arxiv.download_arxiv_paper_by_id("0000.0000", tmp_path))
    assert result["error"]["type"] == "DownloadError"
    session.get.assert_called_once_with(
        "https://arxiv.org/pdf/0000.0000.pdf", timeout=60,
        headers={"User-Agent": "VenusFactory2 (https://venusfactory.bio)"}, allow_redirects=True,
    )
    assert not list(tmp_path.iterdir())


def test_arxiv_skips_absent_and_empty_titles_without_losing_other_records(monkeypatch):
    with patch.dict(sys.modules, {"_deepsearch.response_utils": queries}):
        search = load("search/deepsearch/arxiv_search.py", "_deepsearch.")
    atom = b"""<feed xmlns="http://www.w3.org/2005/Atom">
      <entry><id>incomplete</id></entry>
      <entry><title>  </title></entry>
      <entry><title>Archive</title><id>item</id></entry></feed>"""
    get = Mock(return_value=Mock(content=atom))
    monkeypatch.setattr(search.requests, "get", get)
    output = json.loads(search.query_arxiv("index"))
    assert output["status"] == "success", output
    assert json.loads(output["content"]) == {
        "query": "index", "count": 1,
        "results": [{"source": "arxiv", "title": "Archive", "url": "item", "authors": [],
                     "published": "", "published_date": "", "abstract": ""}],
    }
    get.assert_called_once()


def test_pubmed_query_adapter_loads_without_langchain_wrappers(monkeypatch):
    with patch.dict(sys.modules, {
        "_deepsearch.response_utils": queries,
        "langchain_community": None,
        "langchain_community.utilities": None,
        "langchain_core.documents": None,
    }):
        search = load("search/deepsearch/pubmed_search.py", "_deepsearch.")
    index = b"<eSearchResult><IdList><Id>1</Id></IdList></eSearchResult>"
    results = b"""<PubmedArticleSet><PubmedArticle>
        <PMID>1</PMID><ArticleTitle>Archive</ArticleTitle>
        <PubDate><Year>2005</Year></PubDate></PubmedArticle></PubmedArticleSet>"""
    get = Mock(side_effect=[Mock(content=index), Mock(content=results)])
    monkeypatch.setattr(search.requests, "get", get)
    response = json.loads(search.query_pubmed("index"))
    assert response["status"] == "success"
    assert response["execution_context"]["source"] == "pubmed"
    payload = json.loads(response["content"])
    assert payload["count"] == 1
    assert payload["results"][0]["title"] == "Archive"
    assert payload["results"][0]["published"] == "2005-01-01"
    assert get.call_args_list == [
        call(search.SEARCH_URL, params={"db": "pubmed", "term": "index", "retmax": 5, "retmode": "xml"}, timeout=15),
        call(search.FETCH_URL, params={"db": "pubmed", "id": "1", "retmode": "xml"}, timeout=15),
    ]


def search_adapter(provider, responses, monkeypatch):
    with patch.dict(sys.modules, {"_deepsearch.response_utils": queries}):
        module = load("search/deepsearch/" + provider + "_search.py", "_deepsearch.")
    mocked = Mock(side_effect=[
        body if isinstance(body, Exception) else Mock(content=body.encode("utf-8"))
        for body in responses
    ])
    monkeypatch.setattr(module.requests, "get", mocked)
    return getattr(module, "query_" + provider), mocked


INDEX = "<eSearchResult><IdList><Id>1</Id></IdList></eSearchResult>"
ATOM = '<feed xmlns="http://www.w3.org/2005/Atom">{}</feed>'
PAPER = """<PubmedArticleSet><PubmedArticle><MedlineCitation>
    <PMID>1</PMID><Article><ArticleTitle>An <i>old</i> archive</ArticleTitle>
    <Abstract><AbstractText Label="FIRST">First <b>part</b>.</AbstractText>
              <AbstractText>Second <i>part</i>.</AbstractText></Abstract>
    <AuthorList><Author><LastName>Doe</LastName><Initials>A</Initials></Author>
                <Author><CollectiveName>Editors</CollectiveName></Author></AuthorList>
    </Article></MedlineCitation></PubmedArticle></PubmedArticleSet>"""


@pytest.mark.parametrize("index_ns,fetch_ns", [(False, False), (True, False), (False, True), (True, True)])
def test_pubmed_namespaces_and_section_text(monkeypatch, index_ns, fetch_ns):
    def document(xml, namespaced):
        return xml.replace(">", ' xmlns="urn:test">', 1) if namespaced else xml

    query, http = search_adapter("pubmed", [
        document(INDEX, index_ns), document(PAPER, fetch_ns)
    ], monkeypatch)
    result = json.loads(query("archives"))
    assert result["status"] == "success"
    row, = json.loads(result["content"])["results"]
    assert row["title"] == "An old archive"
    assert row["abstract"] == "First part.\nSecond part."
    assert row["published"] == row["published_date"] == ""
    assert row["authors"] == ["Doe A", "Editors"]
    assert http.call_count == 2


def test_pubmed_book_and_partial_issue_date(monkeypatch):
    xml = """<PubmedArticleSet>
      <PubmedArticle><MedlineCitation><PMID>2</PMID></MedlineCitation></PubmedArticle>
      <PubmedBookArticle><BookDocument><PMID>1</PMID>
        <Book><BookTitle>Index of <i>Archives</i></BookTitle>
        <PubDate><MedlineDate>2005 Winter</MedlineDate></PubDate></Book>
      </BookDocument></PubmedBookArticle></PubmedArticleSet>"""
    query, _ = search_adapter("pubmed", [INDEX, xml], monkeypatch)
    row, = json.loads(json.loads(query("archives"))["content"])["results"]
    assert row["title"] == "Index of Archives"
    assert row["published"] == row["published_date"] == "2005 Winter"


@pytest.mark.parametrize("provider,documents", [
    ("pubmed", [INDEX, PAPER.replace("First <b>part</b>.", "0123456789")]),
    ("arxiv", [ATOM.format("<entry><title>Test</title><summary>0123456789</summary></entry>")]),
])
@pytest.mark.parametrize("limit", [1, 4, 0, -1])
def test_enforce_abstract_limit(monkeypatch, provider, documents, limit):
    query, http = search_adapter(provider, documents, monkeypatch)
    result = json.loads(query("archives", max_content_length=limit))
    if limit < 0:
        assert result["status"] == "error"
        http.assert_not_called()
        return
    row, = json.loads(result["content"])["results"]
    if limit:
        assert row["abstract"] == "0123456789"[:limit]
    else:
        assert row["abstract"].startswith("0123456789")


@pytest.mark.parametrize("provider,document", [
    ("pubmed", "<eSearchResult><Count>0</Count><IdList/></eSearchResult>"),
    ("pubmed", "<eSearchResult><IdList/></eSearchResult>"),
    ("arxiv", ATOM.format("")),
])
def test_true_zero_is_success(monkeypatch, provider, document):
    query, http = search_adapter(provider, [document], monkeypatch)
    result = json.loads(query("archives"))
    assert result["status"] == "success"
    assert json.loads(result["content"]) == {"query": "archives", "count": 0, "results": []}
    http.assert_called_once()


@pytest.mark.parametrize("provider,documents", [
    ("pubmed", [requests.Timeout("sensitive-detail")]),
    ("pubmed", [INDEX, requests.HTTPError("sensitive-detail")]),
    ("pubmed", ["<incomplete>"]),
    ("pubmed", ["<html/>"]),
    ("pubmed", ["<eSearchResult><ERROR>sensitive-detail</ERROR></eSearchResult>"]),
    ("pubmed", ["<eSearchResult><Count>2</Count><IdList/></eSearchResult>"]),
    ("pubmed", [INDEX, "<PubmedArticleSet/>"]),
    ("pubmed", [INDEX, "<PubmedArticleSet><ERROR>bad</ERROR></PubmedArticleSet>"]),
    ("arxiv", [requests.Timeout("sensitive-detail")]),
    ("arxiv", ["<missing>"]),
    ("arxiv", ["<html/>"]),
    ("arxiv", [ATOM.format("<entry><id>http://arxiv.org/api/errors#sensitive-detail</id>"
                            "<title>Error</title></entry>")]),
    ("arxiv", [ATOM.format("<entry><id>1</id></entry>")]),
    ("arxiv", [ATOM.format("<totalResults>3</totalResults>")]),
])
def test_provider_failure_is_not_an_empty_search(monkeypatch, provider, documents, capsys):
    query, _ = search_adapter(provider, documents, monkeypatch)
    result = json.loads(query("archives"))
    assert result["status"] == "error"
    assert result["error"]["type"] == "QueryError"
    assert result["file_info"] is None and "content" not in result
    assert "sensitive-detail" not in json.dumps(result)
    captured = capsys.readouterr()
    assert not captured.out and not captured.err


def test_response_helper_can_load_by_path_without_a_package(monkeypatch):
    # Reproduce a legacy single-file loader without modifying the import path.
    import builtins

    real_import = builtins.__import__
    before = list(sys.path)

    def standalone(name, *args, **kwargs):
        if name.startswith("mcp_tools."):
            raise ModuleNotFoundError("no package", name="mcp_tools")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", standalone)
    helper = load("search/deepsearch/response_utils.py")
    assert helper.error_response("QueryError", "missing") == queries.error_response("QueryError", "missing")
    assert list(sys.path) == before


def test_pubmed_matches_the_index_and_restores_its_order(monkeypatch):
    ids = "<Id>3</Id><Id>1</Id><Id>3</Id><Id>2</Id>"
    index = INDEX.replace("<Id>1</Id>", ids)
    rows = "".join(
        f"<PubmedArticle><PMID>{num}</PMID><ArticleTitle>Item {num}</ArticleTitle></PubmedArticle>"
        for num in (2, 9, 1, 1, 3)
    )
    query, http = search_adapter("pubmed", [index, f"<PubmedArticleSet>{rows}</PubmedArticleSet>"], monkeypatch)
    payload = json.loads(json.loads(query("archives", max_results=2))["content"])
    assert http.call_args.kwargs["params"]["id"] == "3,1"
    assert payload["count"] == 2
    assert [item["title"] for item in payload["results"]] == ["Item 3", "Item 1"]


def test_arxiv_uses_inline_text_and_caps_unique_entries(monkeypatch):
    entry = """<entry><id>{key}</id>
        <title type="xhtml"><div xmlns="http://www.w3.org/1999/xhtml">The <i>index</i></div></title>
        <summary>Part <b>one</b> and two</summary>
        </entry>"""
    data = ATOM.format("".join(entry.format(key=item) for item in ("first", "first", "next", "last")))
    query, _ = search_adapter("arxiv", [data], monkeypatch)
    payload = json.loads(json.loads(query("archives", max_results=2))["content"])
    assert payload["count"] == 2
    assert [row["url"] for row in payload["results"]] == ["first", "next"]
    assert payload["results"][0]["title"] == "The index"
    assert payload["results"][0]["abstract"] == "Part one and two"


@pytest.mark.parametrize("provider,documents", [
    ("pubmed", [INDEX, PAPER.replace("<PMID>1</PMID>", "<PMID>2</PMID>")]),
    ("pubmed", [INDEX.replace("<IdList>", "<Count>0</Count><IdList>"), PAPER]),
    ("arxiv", [ATOM.format("<totalResults>0</totalResults><entry><title>Item</title></entry>")]),
])
def test_inconsistent_provider_record_is_not_cited(monkeypatch, provider, documents):
    query, _ = search_adapter(provider, documents, monkeypatch)
    assert json.loads(query("archives"))["status"] == "error"


@pytest.mark.parametrize("provider", ["pubmed", "arxiv"])
@pytest.mark.parametrize("max_results", [0, -1])
def test_out_of_range_result_limit_skips_provider(monkeypatch, provider, max_results):
    query, http = search_adapter(provider, [], monkeypatch)
    assert json.loads(query("archives", max_results=max_results))["status"] == "error"
    http.assert_not_called()


@pytest.mark.parametrize("provider", ["pubmed", "arxiv"])
def test_legacy_export_and_public_query_handle_timeout_differently(monkeypatch, provider, capsys):
    with patch.dict(sys.modules, {"_deepsearch.response_utils": queries}):
        module = load("search/deepsearch/" + provider + "_search.py", "_deepsearch.")
    http = Mock(side_effect=requests.Timeout("sensitive-detail"))
    monkeypatch.setattr(module.requests, "get", http)
    assert getattr(module, "_" + provider + "_search")("archives") == []
    result = json.loads(getattr(module, "query_" + provider)("archives"))
    assert result["status"] == "error" and result["error"]["type"] == "QueryError"
    assert http.call_count == 2
    assert "sensitive-detail" not in json.dumps(result)
    captured = capsys.readouterr()
    assert not captured.out and not captured.err


def test_arxiv_reported_total_must_cover_the_unique_results(monkeypatch):
    atom = ATOM.format("<totalResults>1</totalResults>"
                       "<entry><title>One</title><id>first</id></entry>"
                       "<entry><title>Two</title><id>second</id></entry>")
    query, _ = search_adapter("arxiv", [atom], monkeypatch)
    assert json.loads(query("archives"))["status"] == "error"
