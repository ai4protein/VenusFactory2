"""Online Model Plaza, from public admission to stored search rows.

The service and provider adapters run normally. Scheduling is synchronous and
the final provider lookup reads fixtures so the tests need no network or keys.
"""
from importlib import import_module
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import backend.scheduler
from backend.web_v2 import model_platform_api as api
from backend.web_v2 import plaza_tools, search_readiness
from backend.web_v2.model_platform import Platform, read, write
from mcp_tools.tools.search.deepsearch._catalogue import CataloguePage

SOURCES = ('arxiv', 'biorxiv', 'duckduckgo', 'github', 'hugging_face', 'pubmed', 'semantic_scholar')
QUERY = 'Bibliography · 目录 β'
ROOT = '/api/model-platform'
ERROR_DETAIL = 'private-provider-diagnostic'


def request(source, **params):
    return {
        'tool_id': 'tool:query_' + source,
        'config': {'parameters': {'query': f'  {QUERY}  ', 'max_results': 2, **params}},
    }


@pytest.fixture
def portal(tmp_path, monkeypatch):
    monkeypatch.setattr('requests.utils.get_environ_proxies', lambda url: {})
    monkeypatch.delenv('HF_ENDPOINT', raising=False)
    monkeypatch.setattr(search_readiness, '_resolves', lambda host: True)
    monkeypatch.setenv('WEBUI_V2_MODE', 'online')
    monkeypatch.setenv('VENUS_RUNTIME_ROOT', str(tmp_path / 'runtime'))
    monkeypatch.setenv('VENUS_JOB_QUEUE_ROOT', str(tmp_path / 'queue'))
    monkeypatch.setenv('VENUS_WORKER_AUTOSTART', '0')
    service = Platform(tmp_path / 'portal')
    start = service.start
    admitted, slots = [], []

    def enqueue(owner, kind, body):
        job = start(owner, kind, body, launch=False)
        admitted.append(job['id'])
        return job

    def execute_in_slot(resource, callback, *args, **kwargs):
        slots.append(resource)
        return callback(*args, **kwargs)

    monkeypatch.setattr(backend.scheduler, 'run_in_slot', execute_in_slot)
    monkeypatch.setattr(api, 'service', service)
    monkeypatch.setattr(service, 'start', enqueue)
    app = FastAPI()
    app.include_router(api.router)
    with TestClient(app) as client:
        yield SimpleNamespace(client=client, service=service, admitted=admitted, slots=slots, app=app)


def lookup_fixture(monkeypatch, source, outcome):
    module = import_module('mcp_tools.tools.search.deepsearch.' + source + '_search')
    function = {'github': '_repositories', 'hugging_face': '_catalogues',
                'duckduckgo': '_lookup'}.get(source, '_lookup_' + source)
    calls = []

    def lookup(query, count, *args, **kwargs):
        calls.append((query, count))
        if outcome == 'offline':
            raise TimeoutError(ERROR_DETAIL)
        rows = [] if outcome == 'empty' else [
            {'title': title, 'url': f'https://example.invalid/{index}'}
            for index, title in enumerate(('Article one', '资料二'))
        ]
        docs = [SimpleNamespace(metadata=row, page_content='Fixture entry') for row in rows]
        if source == 'arxiv':
            return rows
        if source == 'duckduckgo':
            return [{'page_content': doc.page_content, 'metadata': dict(doc.metadata, description='Abstract')}
                    for doc in docs], outcome == 'partial'
        if source in ('github', 'hugging_face'):
            return [CataloguePage(source, docs, outcome == 'partial')]
        return docs

    monkeypatch.setattr(module, function, lookup)
    return calls


def test_all_public_search_tools_are_covered():
    assert {'query_' + source for source in SOURCES} == {
        k for k, spec in plaza_tools.SPECS.items() if spec[0] == 'search'
    }


@pytest.mark.parametrize('source,outcome', [
    (name, result) for name in SOURCES for result in ('records', 'empty', 'offline')
] + [(name, 'partial') for name in ('duckduckgo', 'github', 'hugging_face')])
def test_search_queue_and_download(monkeypatch, portal, source, outcome):
    calls = lookup_fixture(monkeypatch, source, outcome)
    client = portal.client
    detail = client.get(ROOT + '/tools/tool%3Aquery_' + source)
    assert detail.status_code == 200
    assert detail.json()['contract']['required'] == ['query']
    response = client.post(ROOT + '/tools/run', json=request(source))
    assert response.status_code == 200
    job = response.json()
    assert job['status'] == 'queued' and portal.admitted == [job['id']]
    link = ROOT + '/jobs/' + job['id']
    assert client.get(link + '/result').status_code == 409
    portal.service.execute(job['id'])
    after = client.get(link)
    download = client.get(link + '/result')
    assert calls == [(QUERY, 2)]
    assert portal.slots == ['api:web-search']
    assert ERROR_DETAIL not in after.text + download.text
    with TestClient(portal.app) as stranger:
        assert stranger.get(link + '/result').status_code == 404
    if outcome == 'offline':
        assert after.json()['status'] == 'failed'
        assert download.status_code == 409
        return
    assert after.json()['status'] == 'completed' and download.status_code == 200
    result = after.json()['result']
    rows = download.json()['rows']
    assert result['rows'] == len(rows) and result['preview'] == rows
    assert [row['title'] for row in rows] == ([] if outcome == 'empty' else ['Article one', '资料二'])
    assert bool((result.get('metadata') or {}).get('partial')) == (outcome == 'partial')


@pytest.mark.parametrize('source', SOURCES)
@pytest.mark.parametrize('bad', [{'query': ' \n  '}, {'query': ['x']}, {'api_key': ERROR_DETAIL},
                                 {'max_results': True}, {'max_results': 51}])
def test_invalid_search_settings_do_not_admit_a_job(portal, source, bad):
    response = portal.client.post(ROOT + '/tools/run', json=request(source, **bad))
    assert response.status_code in (400, 422)
    assert ERROR_DETAIL not in response.text
    assert not portal.admitted and not portal.slots


def test_platform_json_uses_utf8_and_can_read_a_legacy_local_file(tmp_path, monkeypatch):
    path = tmp_path / 'history.json'
    record = {'query': '资料二'}
    write(path, record)
    assert record['query'] in path.read_bytes().decode('utf8')
    assert read(path) == record
    path.write_bytes(path.read_bytes().decode('utf8').encode('cp936'))
    monkeypatch.setattr('locale.getpreferredencoding', lambda _: 'cp936')
    assert read(path) == record


@pytest.mark.parametrize('key', ['duckduckgo', 'hugging_face'])
def test_unreachable_source_blocks_submission_then_recovers(monkeypatch, portal, key):
    monkeypatch.setattr(search_readiness, '_resolves', lambda host: False)
    body = request(key)
    path = ROOT + '/tools/tool%3Aquery_' + key
    before = portal.client.get(path).json()
    assert before['available'] is False
    assert before['disabled_reason'] == 'source_unreachable'
    response = portal.client.post(ROOT + '/tools/run', json=body)
    assert response.status_code == 503
    assert response.headers['X-Venus-Error'] == 'search-source-unavailable'
    assert QUERY not in response.text
    assert portal.admitted == [] and portal.slots == []
    monkeypatch.setattr(search_readiness, '_resolves', lambda host: True)
    assert portal.client.get(path).json()['available'] is True
    assert portal.client.post(ROOT + '/tools/run', json=body).status_code == 200
    assert len(portal.admitted) == 1


def test_resolution_failure_is_temporary_and_only_checks_known_hosts(monkeypatch):
    import socket
    calls = []

    def resolve(host, port, **kwargs):
        calls.append((host, port))
        if len(calls) == 1:
            raise socket.gaierror('fixture failure')
        return [(1,)]

    monkeypatch.setattr(socket, 'getaddrinfo', resolve)
    monkeypatch.setattr('requests.utils.get_environ_proxies', lambda url: {})
    card = {'id': 'tool:query_duckduckgo', 'available': True, 'runtime_mode': 'online'}
    for other in [dict(card, available=False), dict(card, runtime_mode='local'), dict(card, id='tool:query_arxiv')]:
        assert search_readiness.check_source(other) == other
    assert not calls
    assert not search_readiness.check_source(card)['available']
    assert search_readiness.check_source(card)['available']
    assert calls == [('duckduckgo.com', 443)] * 2
    monkeypatch.setattr('requests.utils.get_environ_proxies', lambda url: {'https': 'fixture'})
    assert search_readiness.check_source(card)['available']
    assert len(calls) == 2


@pytest.mark.parametrize('key,expected', [('', False), ('   ', False), ('test-token', 'test-token')])
def test_catalogue_client_uses_explicit_auth_only(monkeypatch, key, expected):
    hf = import_module('mcp_tools.tools.search.deepsearch.hugging_face_search')

    calls = []
    class Client:
        def __init__(self, *, token):
            calls.append(token)

        def list_models(self, **kwargs):
            return []

        list_datasets = list_models

    monkeypatch.setattr(hf, 'HfApi', Client)
    hf._catalogues(QUERY, 2, key)
    assert calls == [expected]
