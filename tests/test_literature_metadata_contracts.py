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
    path = Path(__file__).resolve().parents[1] / "mcp_tools" / "tools" / relative_path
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
def offline(monkeypatch):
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
