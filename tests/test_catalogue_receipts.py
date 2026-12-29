"""Catalogue clients use synthetic metadata only. No downloads or live services."""

import importlib.util
import json
from types import SimpleNamespace

import pytest

from mcp_tools.tools.search.deepsearch import github_search as gh
from mcp_tools.tools.search.deepsearch import hugging_face_search as hf

QUERY = "archive β"
SECRET = "private-argument"
REPO = {
    "full_name": "archive/report",
    "html_url": "https://github.com/archive/report",
    "language": "Python",
    "license": {"name": "MIT"},
    "topics": ["catalogue"],
    "stargazers_count": 42,
}
MODEL = SimpleNamespace(id="archive/model", downloads=9, likes=2, pipeline_tag="text-classification")
DATASET = SimpleNamespace(id="archive/notes", downloads=4, likes=1)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def block(*args, **kwargs):
        pytest.fail("Unmocked metadata request")

    monkeypatch.setattr(gh.requests.Session, "request", block)
    monkeypatch.setattr(hf, "HfApi", block)


def failure(raw):
    assert SECRET not in raw and QUERY not in raw
    obj = json.loads(raw)
    assert obj["status"] == "error"
    assert obj["error"]["type"] == "QueryError" and obj["error"]["message"]
    assert obj["file_info"] is None and "content" not in obj


def success(raw, source, count, attempts=None):
    assert SECRET not in raw
    obj = json.loads(raw)
    assert obj["status"] == "success"
    ctx = obj["execution_context"]
    assert ctx["source"] == source
    assert type(ctx["query_time_ms"]) is int and ctx["query_time_ms"] >= 0
    data = json.loads(obj["content"])
    assert data["query"] == QUERY and len(data["results"]) == data["count"] == count
    if attempts is None:
        assert set(data) == {"query", "count", "results"}
    else:
        assert data["attempts"] == [{"provider": k, "status": v} for k, v in attempts.items()]
        assert count > 0
    return data["results"]


def mock_github(monkeypatch, payload, status=200):
    calls = []

    def get(url, **kwargs):
        calls.append((url, kwargs))
        if isinstance(payload, Exception):
            raise payload

        def raise_for_status():
            if status >= 400:
                raise gh.requests.HTTPError(SECRET)

        return SimpleNamespace(status_code=status, raise_for_status=raise_for_status, json=lambda: payload)

    monkeypatch.setattr(gh.requests, "get", get)
    return calls


@pytest.mark.parametrize("status", [403, 429, 503])
def test_github_status_error_and_legacy_fallback(monkeypatch, status):
    calls = mock_github(monkeypatch, {"items": [REPO]}, status)
    failure(gh.query_github(QUERY, api_key=SECRET))
    assert gh._github_search(QUERY) == []
    assert len(calls) == 2


@pytest.mark.parametrize(
    "payload",
    [
        gh.requests.Timeout(SECRET),
        PermissionError(SECRET),
        ValueError(SECRET),
        None,
        [],
        {},
        {"message": SECRET, "items": []},
        {"error": SECRET, "items": []},
        {"items": {}},
        {"items": [], "status": "error"},
        {"items": [], "success": False},
        {"items": [], "status": 429},
        {"items": [None]},
        {"items": [{"full_name": 1}]},
        {"items": [{**REPO, "html_url": None}]},
        {"items": [{**REPO, "full_name": "  "}]},
        {"items": [], "total_count": 1},
        {"items": [REPO], "total_count": 0},
        {"items": [], "errorMessage": SECRET},
        {"items": [dict(REPO, success=False)]},
        {"items": [dict(REPO, status="failed")]},
        {"items": [dict(REPO, message="Permission denied")]},
        {"items": [], "incomplete_results": True},
        {"items": [], "total_count": False},
    ],
)
def test_github_query_failure_is_not_an_empty_page(monkeypatch, payload):
    mock_github(monkeypatch, payload)
    failure(gh.query_github(QUERY, api_key=SECRET))


def test_github_true_empty(monkeypatch):
    mock_github(monkeypatch, {"items": [], "total_count": 0, "incomplete_results": False})
    success(gh.query_github(QUERY), "github", 0)


def test_github_metadata_bound_and_request(monkeypatch):
    calls = mock_github(monkeypatch, {"items": [REPO, REPO], "total_count": 4})
    rows = success(gh.query_github(QUERY, 1, SECRET), "github", 1)
    assert rows == [
        {
            "source": "github",
            "title": "archive/report",
            "url": REPO["html_url"],
            "query": QUERY,
            "stars": 42,
            "language": "Python",
            "license": "MIT",
            "topics": ["catalogue"],
        }
    ]
    url, request = calls[0]
    assert url == "https://api.github.com/search/repositories"
    assert request["headers"]["Authorization"] == "token " + SECRET
    assert request["params"] == {"q": QUERY, "sort": "stars", "order": "desc", "per_page": 1}
    assert request["timeout"] > 0
    docs = gh._github_search(QUERY, 1)
    assert len(docs) == 1 and docs[0].metadata == rows[0]
    assert "Repository: archive/report" in docs[0].page_content
    assert "Authorization" not in calls[1][1]["headers"]


@pytest.mark.parametrize(
    "payload",
    [
        {"items": [None, REPO]},
        {"items": [dict(REPO, errors=[SECRET]), REPO]},
        {"items": [REPO], "incomplete_results": True},
    ],
)
def test_github_incomplete_keeps_usable_references(monkeypatch, payload):
    mock_github(monkeypatch, payload)
    rows = success(gh.query_github(QUERY), "github", 1, {"github": "unavailable"})
    assert rows[0]["title"] == "archive/report"


def mock_hub(monkeypatch, models=(), datasets=(), *, modern=False):
    calls = []

    def read(kind, query, limit, sort, direction):
        calls.append((kind, query, limit, sort, direction))
        value = models if kind == "models" else datasets
        if isinstance(value, Exception):
            raise value
        return value() if callable(value) else value

    class Legacy:
        def __init__(self, *, token):
            calls.append(("client", token))

        def list_models(self, *, search, limit, sort, direction):
            return read("models", search, limit, sort, direction)

        def list_datasets(self, *, search, limit, sort, direction):
            return read("datasets", search, limit, sort, direction)

    class Modern(Legacy):
        def list_models(self, *, search, limit, sort):
            return read("models", search, limit, sort, None)

        def list_datasets(self, *, search, limit, sort):
            return read("datasets", search, limit, sort, None)

    monkeypatch.setattr(hf, "HfApi", Modern if modern else Legacy)
    return calls


@pytest.mark.parametrize("modern", [False, True])
def test_hub_search_is_per_catalogue_and_preserves_receipts(monkeypatch, modern):
    calls = mock_hub(monkeypatch, [MODEL, MODEL], [DATASET, DATASET], modern=modern)
    rows = success(hf.query_hugging_face(QUERY, 1, SECRET), "huggingface", 2)
    assert [x["type"] for x in rows] == ["model", "dataset"]
    assert [x["title"] for x in rows] == ["archive/model", "archive/notes"]
    assert [x["url"] for x in rows] == [
        "https://huggingface.co/archive/model",
        "https://huggingface.co/datasets/archive/notes",
    ]
    assert all(x["source"] == "huggingface" and x["query"] == QUERY for x in rows)
    assert calls == [
        ("client", SECRET),
        ("models", QUERY, 1, "downloads", None if modern else -1),
        ("datasets", QUERY, 1, "downloads", None if modern else -1),
    ]
    docs = hf._hugging_face_search(QUERY, 1)
    assert [d.metadata for d in docs] == rows
    assert docs[0].page_content.startswith("Model: archive/model\n")
    assert docs[1].page_content.startswith("Dataset: archive/notes\n")


def test_hub_true_empty(monkeypatch):
    mock_hub(monkeypatch, iter(()), iter(()))
    success(hf.query_hugging_face(QUERY), "huggingface", 0)


@pytest.mark.parametrize("kind", ["models", "datasets"])
@pytest.mark.parametrize(
    "issue",
    [
        TimeoutError(SECRET),
        PermissionError(SECRET),
        None,
        {},
        "",
        [None],
        [SimpleNamespace(id="  ")],
        [SimpleNamespace(id=False)],
    ],
)
def test_hub_partial_failure_without_any_rows_is_an_error(monkeypatch, kind, issue):
    mock_hub(monkeypatch, **{kind: issue})
    failure(hf.query_hugging_face(QUERY, api_key=SECRET))
    assert hf._hugging_face_search(QUERY) == []


@pytest.mark.parametrize("kind", ["models", "datasets"])
def test_hub_preserves_other_catalogue_after_failure(monkeypatch, kind):
    rows = {"models": [MODEL], "datasets": [DATASET]}
    rows[kind] = TimeoutError(SECRET)
    mock_hub(monkeypatch, **rows)
    attempts = {k: "unavailable" if k == kind else "completed" for k in rows}
    found = success(hf.query_hugging_face(QUERY), "huggingface", 1, attempts)
    assert found[0]["title"] == (DATASET.id if kind == "models" else MODEL.id)
    assert [x.metadata for x in hf._hugging_face_search(QUERY)] == found


def test_lazy_failure_after_one_hit_does_not_discard_the_hit(monkeypatch):
    def interrupted():
        yield DATASET
        raise OSError(SECRET)

    mock_hub(monkeypatch, datasets=interrupted)
    attempts = {"models": "empty", "datasets": "unavailable"}
    rows = success(hf.query_hugging_face(QUERY), "huggingface", 1, attempts)
    assert rows[0]["title"] == DATASET.id


def test_hub_bad_record_does_not_break_the_next_one(monkeypatch):
    mock_hub(monkeypatch, models=[None, SimpleNamespace(id="archive/short")])
    attempts = {"models": "unavailable", "datasets": "empty"}
    rows = success(hf.query_hugging_face(QUERY), "huggingface", 1, attempts)
    assert rows[0]["title"] == "archive/short"


def test_hub_client_error_is_safe(monkeypatch):
    def fail(**kwargs):
        raise PermissionError(SECRET)

    monkeypatch.setattr(hf, "HfApi", fail)
    failure(hf.query_hugging_face(QUERY, api_key=SECRET))
    assert hf._hugging_face_search(QUERY) == []


@pytest.mark.parametrize(("query", "limit"), [("  ", 1), (None, 1), (QUERY, 0), (QUERY, -1), (QUERY, True)])
def test_invalid_inputs_are_rejected_locally(monkeypatch, query, limit):
    github_calls = mock_github(monkeypatch, {"items": []})
    hub_calls = mock_hub(monkeypatch)
    failure(gh.query_github(query, limit))
    failure(hf.query_hugging_face(query, limit))
    assert not github_calls and not hub_calls


@pytest.mark.parametrize("provider", [gh, hf])
def test_direct_file_loaders_remain_supported(provider):
    spec = importlib.util.spec_from_file_location("isolated_catalogue", provider.__file__)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    entry = "query_github" if provider is gh else "query_hugging_face"
    assert callable(getattr(module, entry))


def test_legacy_aggregate_keeps_available_sources(monkeypatch):
    from mcp_tools.tools.search.source.dataset_search import dataset_search

    mock_github(monkeypatch, {"items": [REPO]})
    mock_hub(monkeypatch, [MODEL], TimeoutError(SECRET))
    results = json.loads(dataset_search(QUERY, source="github,hugging_face"))
    assert [(r["source"], r["title"]) for r in results] == [
        ("github", REPO["full_name"]),
        ("huggingface", MODEL.id),
    ]
    assert all(r["abstract"] for r in results)
    assert SECRET not in json.dumps(results)


def test_hub_stops_before_fetching_a_later_page(monkeypatch):
    def entries():
        yield MODEL
        pytest.fail("Listing continued after the per-catalogue limit")

    mock_hub(monkeypatch, models=entries)
    rows = success(hf.query_hugging_face(QUERY, 1), "huggingface", 1)
    assert rows[0]["title"] == MODEL.id
