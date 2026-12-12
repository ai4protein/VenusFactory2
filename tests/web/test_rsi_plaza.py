import json
from pathlib import Path
from types import SimpleNamespace
import zipfile
import pytest

from backend.web_v2.rsi_plaza import RsiPlaza


@pytest.fixture
def case(tmp_path, monkeypatch):
    monkeypatch.setattr('backend.web_v2.rsi_legacy_cases.cards', lambda query='': [])
    gid = 'a' * 32
    base = tmp_path / 'alice'
    folder = base / gid
    workspace = folder / 'workspace'
    workspace.mkdir(parents=True)
    (workspace / 'model.py').write_text('def run(x): return x\n')
    (workspace / 'README.md').write_text('# My model\n')
    (workspace / '.env').write_text('PRIVATE_SECRET=not-for-export')
    (folder / 'worker-control.json').write_text('private control')
    state = {'status': 'completed', 'definition': {'goal': {'objective': 'Study a model'}}, 'progress': {}, 'cycles': []}
    (folder / 'goal.json').write_text(json.dumps(state))
    meta = {'session_id': 'alice', 'spec': {'driver': 'autonomous_research.v1', 'objective': 'Study a model'}, 'created_at': 5, 'status': 'completed'}
    (base / (gid + '.json')).write_text(json.dumps(meta))
    def metadata(sid, identity):
        if sid != 'alice' or identity != gid: raise FileNotFoundError()
        return folder, base / (gid + '.json'), meta
    science = SimpleNamespace(session_folder=lambda sid: tmp_path / sid, metadata=metadata, live=lambda folder: False)
    service = RsiPlaza(science, tmp_path / 'library')
    return service, 'research:alice:' + gid, workspace


def test_private_case_preview_and_export(case):
    service, identity, workspace = case
    assert service.listing({'alice'})['total'] == 1
    detail = service.detail(identity, {'alice'})
    assert detail['readme'] == 'README.md' and detail['report'] == 'REPORT.md'
    assert service.preview(identity, {'alice'}, 'README.md')['text'] == '# My model\n'
    assert not any('.env' in f['path'] or 'worker-control' in f['path'] for f in detail['files'])
    archive = service.download(identity, {'alice'})
    with zipfile.ZipFile(archive) as z:
        assert 'model.py' in z.namelist() and 'REPORT.md' in z.namelist()
        assert not any('.env' in n or 'worker-control' in n for n in z.namelist())
    archive.close()


def test_cross_session_access_and_listing_are_denied(case):
    service, identity, _ = case
    assert service.listing({'bob'})['items'] == []
    for fn, args in ((service.detail, ()), (service.preview, ('model.py',)), (service.download, ())):
        with pytest.raises(FileNotFoundError): fn(identity, {'bob'}, *args)


@pytest.mark.parametrize('path', ['../goal.json', '/etc/passwd', '.env', 'x/../../goal.json', 'worker-control.json'])
def test_unsafe_or_nonrepository_paths_are_denied(case, path):
    service, identity, _ = case
    with pytest.raises((ValueError, FileNotFoundError)): service.preview(identity, {'alice'}, path)


def test_symlink_and_hardlink_cannot_export_host_files(case, tmp_path):
    import os
    service, identity, workspace = case
    secret = tmp_path / 'host-secret'
    secret.write_text('secret')
    (workspace / 'linked.py').symlink_to(secret)
    assert 'linked.py' not in [f['path'] for f in service.detail(identity, {'alice'})['files']]
    os.link(secret, workspace / 'hard.py')
    with pytest.raises(ValueError): service.detail(identity, {'alice'})


def test_listing_does_not_read_repository_files(case, monkeypatch):
    service, _, _ = case
    monkeypatch.setattr(service, 'resolve', lambda *args: pytest.fail('Listing must not read full projects'))
    monkeypatch.setattr('backend.web_v2.rsi_plaza.project_files', lambda *args, **kwargs: pytest.fail('Listing must not scan files'))
    assert service.listing({'alice'}, query='model', limit=1)['total'] == 1


def test_only_operator_curated_public_cases_are_listed(case):
    service, _, _ = case
    from agent.harness.capability_catalog import register
    from agent.harness.curated_publication import publication_record
    manifest = {'id': 'b'*64, 'name': 'Reviewed method', 'description': 'A small model', 'validation': {},
                'review_spec': {'kind': 'model', 'author': 'Researcher', 'version': '1',
                                'scope': {'proteins': ['plant'], 'properties': ['activity'], 'scenarios': ['lab']}}}
    receipt = {'receipt_sha256': 'c'*64}
    register(service.library, manifest, receipt, 'goal-1')
    assert service.listing(set())['items'] == []
    decision = publication_record(manifest, receipt, 'goal-1', author_email='author@example.org', curator='operator')
    register(service.library, manifest, receipt, 'goal-1', publication=decision)
    listed = service.listing(set())
    assert listed['total'] == 1 and listed['items'][0]['author_email'] == 'author@example.org'
    assert service.listing(set(), view='mine')['items'] == []


@pytest.mark.parametrize('online', [True, False])
def test_rsi_execution_is_retired_in_both_modes(monkeypatch, online):
    from mcp_tools.tools import runtime_tool_policy as policy
    from mcp_tools.models.evolved.policy import RSI_TOOL_NAMES
    monkeypatch.setattr(policy, 'is_online_mode', lambda: online)
    for name in RSI_TOOL_NAMES:
        assert not policy.is_tool_allowed(name)
        with pytest.raises(RuntimeError, match='RSI Plaza'):
            policy.assert_tool_allowed(name)
    from mcp_tools.tools.capability_policy import assert_model_enabled, CapabilityDisabled
    for identity in ('scientist:' + 'a'*64, 'capability:' + 'b'*64):
        with pytest.raises(CapabilityDisabled, match='RSI Plaza'): assert_model_enabled(identity)


def test_model_plaza_does_not_resolve_old_rsi_ids(tmp_path):
    from backend.web_v2.model_platform import Platform
    service = Platform(tmp_path)
    for identity in ('scientist:old', 'capability:old'):
        with pytest.raises(FileNotFoundError): service.model('alice', identity)
        with pytest.raises(ValueError): service.require_available({'id': identity, 'adapter': 'scientist'})


def test_legacy_operator_library_is_local_only(monkeypatch):
    from backend.web_v2 import rsi_legacy_cases as legacy
    monkeypatch.setattr('mcp_tools.tools.runtime_tool_policy.is_local_mode', lambda: False)
    assert legacy.cards() == []
    with pytest.raises(FileNotFoundError): legacy.documents('a'*64)


def test_unlisted_public_readme_is_never_read_or_exported(case, monkeypatch, tmp_path):
    service, _, _ = case
    from agent.harness.capability_catalog import register
    from agent.harness.curated_publication import publication_record
    bundle = tmp_path / 'public-bundle'
    bundle.mkdir()
    (bundle / 'model.py').write_text('def run(x): return x\n')
    (bundle / 'README.md').write_text('unreviewed-private-sentinel')
    (bundle / 'REPORT.md').write_text('unreviewed-report-sentinel')
    manifest = {'id':'d'*64, 'name':'Curated method', 'description':'Reviewed case', 'validation':{},
                'source':'model.py', 'files': {'model.py':'f'*64},
                'review_spec': {'kind':'model','author':'Researcher','version':'1',
                                'scope':{'proteins':['plant'],'properties':['activity'],'scenarios':['lab']}}}
    receipt = {'receipt_sha256':'e'*64}
    decision = publication_record(manifest, receipt, 'goal', author_email='author@example.org', curator='operator')
    register(service.library, manifest, receipt, 'goal', publication=decision)
    monkeypatch.setattr('agent.harness.research_workspace.admitted_manifest', lambda *args: (bundle, manifest, receipt))
    identity = 'capability:' + manifest['id']
    detail = service.detail(identity, set())
    assert {r['path'] for r in detail['files']} == {'README.md', 'REPORT.md', 'model.py'}
    archive = service.download(identity, set())
    with zipfile.ZipFile(archive) as z:
        assert set(z.namelist()) == {r['path'] for r in detail['files']}
        for path in ('README.md', 'REPORT.md', 'model.py'):
            text = service.preview(identity, set(), path)['text']
            assert 'unreviewed' not in text
            assert z.read(path).decode() == text
    archive.close()


def test_streamed_archive_budget_rechecks_growing_files(case, monkeypatch):
    service, identity, workspace = case
    (workspace / 'model.py').write_text('x'*10000)
    # Model a file that grew after metadata was inspected.
    monkeypatch.setattr(service, '_names', lambda *args: [{'path':'model.py','size':1}])
    monkeypatch.setattr('backend.web_v2.rsi_plaza.MAX_ARCHIVE', 5000)
    with pytest.raises(ValueError, match='archive budget'):
        service.download(identity, {'alice'})


def test_local_legacy_model_exports_recorded_artifacts_without_execution(tmp_path, monkeypatch):
    from backend.web_v2 import rsi_legacy_cases as legacy
    monkeypatch.setattr('mcp_tools.tools.runtime_tool_policy.is_local_mode', lambda: True)
    key = {'scope': {'protein':'plant protein','target':'activity'}, 'plugin_id':'fixture.v1'}
    source = 'def predict(rows): return [0 for row in rows]\n'
    publication = {'key':key, 'origin':{'stage':'activity'},
                   'packet':{'model':{'recipe':{'source_code':source},'parameters':{'bias':0}},
                             'assessment':{'metrics':{'error':1}}}}
    reads = []
    store = SimpleNamespace(root=tmp_path / 'legacy', inspect_publication=lambda identity: (reads.append(identity) or publication))
    monkeypatch.setattr(legacy, 'library', lambda: store)
    monkeypatch.setattr(legacy, '_metadata', lambda *args: [{'entry_id':'f'*64,'key':key,'origin':{'stage':'activity'}}])
    science = SimpleNamespace(session_folder=lambda sid: tmp_path / sid)
    service = RsiPlaza(science, tmp_path / 'curated')
    listing = service.listing(set())
    assert listing['total'] == 1 and not reads
    identity = listing['items'][0]['id']
    detail = service.detail(identity, set())
    assert detail['status'] == 'recorded' and detail['visibility'] == 'private'
    assert service.preview(identity, set(), 'model.py')['text'] == source
    archive = service.download(identity, set())
    with zipfile.ZipFile(archive) as z:
        assert set(z.namelist()) == {r['path'] for r in detail['files']}
        assert z.read('model.py').decode() == source
        assert json.loads(z.read('model.json'))['parameters']['bias'] == 0
    archive.close()


def test_private_case_report_matches_scientist_and_other_files_skip_report_rendering(case, monkeypatch):
    from backend.web_v2.research_delivery import report

    service, identity, workspace = case
    folder = workspace.parent
    goal_file = folder / 'goal.json'
    state = json.loads(goal_file.read_text())
    state['cycles'] = [{'index': 0, 'status': 'completed'}]
    goal_file.write_text(json.dumps(state))
    episode = folder / 'episodes/cycle_000'
    episode.mkdir(parents=True)
    (episode / 'review.json').write_text(json.dumps({
        'decision': 'needs_revision', 'summary': 'Check empty rows.', 'issues': ['Verify missing data.']}))
    expected = report(state, folder)
    assert 'Check empty rows.' in expected
    assert service.preview(identity, {'alice'}, 'REPORT.md')['text'] == expected
    with service.download(identity, {'alice'}) as archive, zipfile.ZipFile(archive) as project:
        assert project.read('REPORT.md').decode() == expected
    with pytest.raises(FileNotFoundError):
        service.preview(identity, {'another-session'}, 'REPORT.md')
    monkeypatch.setattr('backend.web_v2.rsi_plaza.report',
                        lambda *args: pytest.fail('Source preview must not read the case review'))
    assert service.preview(identity, {'alice'}, 'model.py')['text'] == (workspace / 'model.py').read_text()


def test_cold_listing_coalesces_reads_and_starts_ttl_after_loading(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from backend.web_v2 import rsi_legacy_cases as legacy
    from mcp_tools.models.evolved import catalog

    now = [59.0]
    calls = []
    monkeypatch.setattr(legacy, "time", SimpleNamespace(monotonic=lambda: now[0]))
    monkeypatch.setattr(legacy, "_snapshot", None)
    gate = Barrier(4)

    def load(store):
        calls.append(store.root)
        now[0] += 70
        return {"models": [{"entry_id": "fixture"}]}

    def read():
        gate.wait(timeout=5)
        return legacy._metadata(str(tmp_path))

    monkeypatch.setattr(catalog, "recorded_metadata", load)
    with ThreadPoolExecutor(max_workers=4) as pool:
        replies = [pool.submit(read) for _ in range(4)]
        assert all(f.result(timeout=10) == [{"entry_id": "fixture"}] for f in replies)
    now[0] += 59
    legacy._metadata(str(tmp_path))
    assert calls == [tmp_path]
    now[0] += 2
    legacy._metadata(str(tmp_path))
    assert calls == [tmp_path, tmp_path]
    legacy._metadata(str(tmp_path / "other"))
    assert calls[-1] == tmp_path / "other"


def test_legacy_read_failure_never_becomes_a_successful_empty_list(tmp_path, monkeypatch):
    from backend.web_v2 import rsi_legacy_cases as legacy
    from mcp_tools.models.evolved import catalog

    monkeypatch.setattr(legacy, "_snapshot", None)
    def failed(store):
        raise ValueError("invalid manifest")
    monkeypatch.setattr(catalog, "recorded_metadata", failed)
    with pytest.raises(ValueError, match="invalid manifest"):
        legacy._metadata(str(tmp_path))
    monkeypatch.setattr(catalog, "recorded_metadata", lambda store: {"models": [1]})
    assert legacy._metadata(str(tmp_path)) == [1]


def test_listing_avoids_loading_local_chats_but_checks_online_owners(monkeypatch):
    import asyncio
    from fastapi import HTTPException
    from backend.web_v2 import rsi_plaza_api as api
    from backend.web_v2.chat_api import _shared

    auth, reads = [], []
    async def visible(request):
        return {"a", "b"}
    async def load(sid):
        reads.append(sid)
        return {"session_id": sid}
    def authorize(state, request):
        if state["session_id"] != "a":
            raise HTTPException(403)

    monkeypatch.setattr(api, "require_same_origin", auth.append)
    monkeypatch.setattr(_shared, "get_visible_session_ids", visible)
    monkeypatch.setattr(_shared, "_get_session_or_404", load)
    monkeypatch.setattr(_shared, "_assert_session_access", authorize)
    monkeypatch.setattr(_shared, "_runtime_mode", lambda: "local")
    assert asyncio.run(api.sessions("local")) == {"a", "b"}
    assert not reads
    monkeypatch.setattr(_shared, "_runtime_mode", lambda: "online")
    assert asyncio.run(api.sessions("public", "capability:x")) == set()
    assert asyncio.run(api.sessions("hidden", "research:missing:x")) == set()
    assert not reads
    assert asyncio.run(api.sessions("foreign", "research:b:x")) == set()
    assert reads == ["b"]
    assert asyncio.run(api.sessions("allowed", "research:a:x")) == {"a"}
    assert asyncio.run(api.sessions("list")) == {"a"}
    assert auth == ["local", "public", "hidden", "foreign", "allowed", "list"]
