"""Check public profile identity, availability and isolation from prediction jobs."""
from collections import Counter
from hashlib import sha256
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.web_v2 import model_platform_api as api
from backend.web_v2 import profile_registry as profiles

BASE = "/api/model-platform"
CATALOG = BASE + "/catalog"
DETAIL = BASE + "/profiles/"


@pytest.fixture
def client(monkeypatch):
    def unexpected(*_args, **_kwargs):
        pytest.fail("A browser profile must not enumerate server jobs or private models")

    monkeypatch.setattr(api.service, "catalog", unexpected)
    monkeypatch.setattr(api.service, "model", unexpected)
    app = FastAPI()
    app.include_router(api.router)
    app.dependency_overrides[api.owner] = lambda: "test"
    with TestClient(app) as session:
        yield session


def test_complete_profile_registry_and_current_public_download_agree(client):
    raw = profiles.INDEX.read_bytes()
    doc = json.loads(raw)
    expected = doc["profiles"]
    tag = sha256(raw).hexdigest()
    counts = Counter(p["group"] for p in expected)
    panels = {p["panel"]: p for p in doc["releases"]}
    rows = []
    for offset in range(0, len(expected), 37):
        result = client.get(CATALOG, params=dict(kind="profile", offset=offset, limit=37))
        assert result.status_code == 200
        page = result.json()
        assert page["index_sha256"] == tag
        assert page["registered"] == page["total"] == doc["count"]
        assert Counter(page["categories"]) == counts
        assert not page["unavailable_sources"] and not page["unavailable_tools"]
        rows.extend(page["items"])
    assert len(rows) == len(expected) == len({row["id"] for row in rows})
    assert len({row["parameterSha256"] for row in expected}) == len(rows)
    for card, p in zip(rows, expected):
        assert card["version"] == p["version"]
        assert card["visibility"] == "public" and card["source"] == "pfam"
        assert card["node_kind"] == card["model_type"] == "profile"
        assert card["available"] and card["execution"] == "browser" and not card["predictable"]
        assert card["input_kind"] == "fixed_reference"
        assert card["detail_url"] == DETAIL + card["version"]
        detail = profiles.detail(card["id"])
        assert detail == profiles.detail(card["version"])
        assert all(detail[k] == v for k, v in card.items())
        assert detail["index_sha256"] == tag
        assert detail["parameter_sha256"] == p["parameterSha256"]
        assert detail["release"] == panels[p["panel"]]
        assert detail["reference_count"] == panels[p["panel"]]["references"]
        assert detail["cross_references"] == p["crossReferences"]
        assert all(set(r) == {"gene", "id", "label"} for r in detail["cross_references"])


def test_queries_and_details_use_the_same_public_revision(client):
    doc = json.loads(profiles.INDEX.read_bytes())
    chosen = doc["profiles"][-1]
    key = chosen["id"]
    for field in ("id", "version", "name", "interpro", "relatedPmid", "zh"):
        page = client.get(CATALOG, params=dict(source="pfam", query=chosen[field].lower())).json()
        assert key in {item["id"] for item in page["items"]}
    for word in ("PF00041", "ＰＦ０００４１"):
        result = client.get(CATALOG, params=dict(query=word, model_type="profile")).json()
        assert result["total"] == 1 and result["items"][0]["id"] == "PF00041"
    for record in chosen["crossReferences"]:
        assert key in {row["id"] for row in profiles.catalog(query=record["id"], limit=100)["items"]}
    narrowed = client.get(CATALOG, params=dict(category=chosen["group"], kind="profile", limit=7)).json()
    assert all(p["category"] == chosen["group"] for p in narrowed["items"])
    assert narrowed["total"] == narrowed["categories"][chosen["group"]]
    assert sum(narrowed["categories"].values()) == doc["count"]
    by_id = client.get(DETAIL + key.lower())
    assert by_id.status_code == 200 and by_id.json() == client.get(DETAIL + chosen["version"]).json()
    assert by_id.json()["related_pmid"] == chosen["relatedPmid"]
    assert client.get(DETAIL + chosen["version"] + "999").status_code == 404
    assert client.get(DETAIL + "unknown").status_code == 404
    assert client.get(DETAIL + "PF00000").status_code == 404
    assert client.post(DETAIL + key).status_code == 405


@pytest.mark.parametrize("extra", [
    {"mine": "true"}, {"source": "community"}, {"source": "platform"}, {"model_type": "tool"},
    {"query": "__proto__"}, {"query": "--"}, {"query": "PF00041.9999999"}, {"offset": 100000},
])
def test_profile_query_never_broadens_to_other_catalogs(client, extra):
    page = client.get(CATALOG, params=dict(kind="profile", **extra))
    assert page.status_code == 200 and not page.json()["items"]
    if "offset" not in extra:
        assert page.json()["total"] == 0


@pytest.mark.parametrize("extra", [{"query": "X" * 201}, {"limit": 0}, {"limit": 101}, {"offset": -1}])
def test_http_limits_also_apply_to_profiles(client, extra):
    assert client.get(CATALOG, params=dict(kind="profile", **extra)).status_code == 422


@pytest.mark.parametrize("problem", [
    "missing", "truncated", "duplicate", "panel", "digest", "page", "engine", "id", "unexpected", "link", "topics",
])
def test_incomplete_release_is_not_a_silent_empty_catalog(client, tmp_path, monkeypatch, problem):
    doc = json.loads(profiles.INDEX.read_bytes())
    path = tmp_path / "public.json"
    monkeypatch.setattr(profiles, "INDEX", path)
    if problem == "truncated":
        path.write_bytes(b"{")
    elif problem != "missing":
        first, last = doc["profiles"][0], doc["profiles"][-1]
        if problem == "duplicate":
            last["parameterSha256"] = first["parameterSha256"]
        if problem == "panel":
            doc["releases"][0]["profiles"] += 1
        if problem == "digest":
            last["weightSha256"] = "invalid"
        if problem == "page":
            last["page"] = "other"
        if problem == "engine":
            doc["engine"] = "unknown"
        if problem == "id":
            last["id"] = last["version"]
            last["page"] = "/models/profiles?profile=" + last["id"]
        if problem == "unexpected":
            first["crossReferences"][0]["extra"] = "not a public field"
        if problem == "link":
            last["crossReferences"].append(last["crossReferences"][0])
        if problem == "topics":
            doc["groups"][first["group"]] = []
        path.write_text(json.dumps(doc), encoding="utf8")
    for url in (CATALOG + "?kind=profile", DETAIL + "PF00041"):
        result = client.get(url)
        assert result.status_code == 503 and str(tmp_path) not in result.text
