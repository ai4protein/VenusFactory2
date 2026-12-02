"""An accepted runtime switches by receipt; existing tasks keep their immutable paths."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from shutil import copytree
import threading

import pytest

from scripts.bootstrap import harnesses
from scripts.bootstrap.common import atomic_json, digest, read_json


def binary(root, directory, version):
    path = directory / 'bin' / 'codex'
    path.parent.mkdir(parents=True)
    path.write_text('#!/bin/sh\necho codex-cli ' + version + '\n')
    path.chmod(0o700)
    return {'id': 'codex', 'version': version, 'binary_sha256': digest(path),
            'paths': {'codex_bin': str(path.relative_to(root))}, 'verification': 'cli_only'}


def receipt_path(root):
    return root / 'runtime/local/harnesses/codex/installation.json'


def report(root, candidate):
    path = root / 'qa.json'
    atomic_json(path, {'schema': 'venus.harness-acceptance.v1', 'harness': candidate['id'], 'status': 'passed',
                       'version': candidate['version'], 'binary_sha256': candidate['binary_sha256'],
                       'offline': {'status': 'passed'}, 'live': {'status': 'passed'}})
    return path


@pytest.fixture
def installs(monkeypatch):
    monkeypatch.setattr(harnesses, 'install_package', lambda root, name, version, prefix, env: binary(root, prefix, version))


def test_legacy_install_survives_activation_and_rollback(tmp_path, installs):
    active = receipt_path(tmp_path)
    legacy = binary(tmp_path, active.parent, '0.10.0')
    atomic_json(active, legacy)
    assert harnesses.install(tmp_path, None, 'codex')['reused']
    v = harnesses.stage(tmp_path, None, 'codex', '0.20.0')
    assert read_json(active) == legacy
    assert harnesses.stage(tmp_path, None, 'codex', '0.20.0') == v
    assert v['observed_version'] == 'codex-cli 0.20.0'
    path = report(tmp_path, v)
    harnesses.activate(tmp_path, 'codex', '0.20.0', path)
    assert read_json(active)['verification'] == 'accepted'
    assert harnesses.health(tmp_path, 'codex')['version'] == '0.20.0'
    harnesses.activate(tmp_path, 'codex', '0.20.0', path)
    assert read_json(active)['previous']['paths'] == legacy['paths']
    harnesses.rollback(tmp_path, 'codex')
    assert read_json(active)['paths'] == legacy['paths']
    assert (tmp_path / v['paths']['codex_bin']).exists()


@pytest.mark.parametrize('field,value', [('version','0.20.1'),('harness','claude-code'),('binary_sha256','bad'),
                                        ('live',{'status':'rate_limited'}),('offline',{'status':'skipped'})])
def test_rejects_unverified_activation(tmp_path, installs, field, value):
    v = harnesses.stage(tmp_path, None, 'codex', '0.20.0')
    path = report(tmp_path, v)
    obj = read_json(path); obj[field] = value; atomic_json(path, obj)
    with pytest.raises(ValueError, match='passing offline and live'):
        harnesses.activate(tmp_path, 'codex', '0.20.0', path)
    assert not receipt_path(tmp_path).exists()


def test_corrupt_candidate_cannot_replace_a_working_installation(tmp_path, installs):
    v = harnesses.stage(tmp_path, None, 'codex', '0.20.0')
    path = report(tmp_path, v)
    (tmp_path / v['paths']['codex_bin']).write_text('corrupt')
    with pytest.raises(ValueError, match='checksum'):
        harnesses.activate(tmp_path, 'codex', '0.20.0', path)
    assert not receipt_path(tmp_path).exists()


def test_rollback_first_activation_restores_default_resolver(tmp_path, installs):
    v = harnesses.stage(tmp_path, None, 'codex', '0.20.0')
    harnesses.activate(tmp_path, 'codex', '0.20.0', report(tmp_path, v))
    assert harnesses.rollback(tmp_path, 'codex')['status'] == 'default_resolution'
    assert not receipt_path(tmp_path).exists()
    admitted = harnesses.candidate_receipt(tmp_path, 'codex', '0.20.0')
    assert admitted['verification'] == 'accepted' and admitted['binary_sha256'] == v['binary_sha256']


def test_retries_use_a_fresh_nonrelocated_prefix(tmp_path, monkeypatch):
    prefixes = []
    def flaky(root, name, version, prefix, env):
        prefixes.append(prefix)
        if len(prefixes) == 1:
            (prefix / 'partial').write_text('partial')
            raise OSError('simulated interrupted install')
        return binary(root, prefix, version)
    monkeypatch.setattr(harnesses, 'install_package', flaky)
    with pytest.raises(OSError, match='interrupted'):
        harnesses.stage(tmp_path, None, 'codex', '0.20.0')
    assert not prefixes[0].exists() and not receipt_path(tmp_path).exists()
    v = harnesses.stage(tmp_path, None, 'codex', '0.20.0')
    assert (tmp_path / v['paths']['codex_bin']).is_relative_to(prefixes[1])
    assert prefixes[0] != prefixes[1]


def test_parallel_stage_and_reader_never_see_partial_candidate(tmp_path, monkeypatch):
    started, proceed = threading.Event(), threading.Event()
    def slow(root, name, version, prefix, env):
        result = binary(root, prefix, version)
        started.set()
        assert proceed.wait(8)
        return result
    monkeypatch.setattr(harnesses, 'install_package', slow)
    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(harnesses.stage, tmp_path, None, 'codex', '0.20.0')
        assert started.wait(8)
        try:
            with pytest.raises(RuntimeError, match='initializer'):
                harnesses.stage(tmp_path, None, 'codex', '0.20.0')
            with pytest.raises(ValueError, match='No staged receipt'):
                harnesses.candidate_receipt(tmp_path, 'codex', '0.20.0')
        finally:
            proceed.set()
        assert future.result() == harnesses.candidate_receipt(tmp_path, 'codex', '0.20.0')


@pytest.mark.parametrize('observed,pinned,ok', [('v0.2.2-rc.2','0.2.2rc2',True),
    ('0.2.3-alpha.3','0.2.3a3',True),('0.2.3-alpha.3','0.2.3',False),
    ('1.2.3-canary.1','1.2.3',False)])
def test_release_channels_are_exact(observed, pinned, ok):
    assert harnesses.version_matches(observed, pinned) is ok


def test_sdk_source_fingerprint_is_required_for_admission(tmp_path, monkeypatch, native_harness_paths):
    name, version = 'deepseek-harness', '1.2.3'
    source = native_harness_paths(version)

    def sdk(root, name, version, prefix, env):
        site = copytree(source['dsh_site'], prefix / 'site')
        binary = site / Path(source['dsh_bin']).relative_to(source['dsh_site'])
        return {'id': name, 'version': version, 'verification': 'cli_only',
                'paths': {'dsh_site': str(site.relative_to(root)), 'dsh_bin': str(binary.relative_to(root))}}

    monkeypatch.setattr(harnesses, 'install_package', sdk)
    candidate = harnesses.stage(tmp_path, None, name, version)
    path = report(tmp_path, candidate)
    with pytest.raises(ValueError, match='passing offline and live'):
        harnesses.activate(tmp_path, name, version, path)
    # An older staged receipt can still be tested. Only a new report binds the SDK.
    legacy = dict(candidate)
    legacy.pop('sdk_sha256')
    base = tmp_path / 'runtime/local/harnesses' / name
    atomic_json(base / 'versions' / version / 'installation.json', legacy)
    atomic_json(base / 'installation.json', legacy)
    assert harnesses.health(tmp_path, name)['status'] == 'ready'
    assert harnesses.candidate_receipt(tmp_path, name, version)['sdk_sha256'] == candidate['sdk_sha256']
    source_file = tmp_path / candidate['paths']['dsh_site'] / 'deepseek_harness/__init__.py'
    source_file.write_text('# changed since evaluation')
    atomic_json(path, {**read_json(path), 'sdk_sha256': candidate['sdk_sha256']})
    with pytest.raises(ValueError, match='passing offline and live'):
        harnesses.activate(tmp_path, name, version, path)
    source_file.write_text('')
    assert harnesses.activate(tmp_path, name, version, path)['sdk_sha256'] == candidate['sdk_sha256']
    source_file.write_text('# changed after approval')
    assert harnesses.health(tmp_path, name)['status'] == 'failed'
    with pytest.raises(ValueError, match='SDK checksum mismatch'):
        harnesses.candidate_receipt(tmp_path, name, version)
