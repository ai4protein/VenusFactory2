"""Stage immutable Harness releases and select the active release atomically."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from .common import InstallLock, atomic_json, capture, digest, inside, read_json
from .harness_packages import RECIPES, check_version_id, install_package, version_matches


def names(value):
    result = list(RECIPES) if value == 'all' else list(dict.fromkeys(x.strip() for x in (value or '').split(',') if x.strip()))
    unknown = set(result) - set(RECIPES)
    if unknown:
        raise ValueError('Unknown harness: ' + ','.join(sorted(unknown)))
    return result


def _base(root, name):
    if name not in RECIPES:
        raise ValueError(f'Unknown harness: {name}')
    return inside(root, Path('runtime/local/harnesses') / name)


def _verified(root, name, record, directory, *, initial=False):
    recipe = RECIPES[name]
    if not isinstance(record, dict) or record.get('id') != name:
        raise ValueError(f'Invalid {name} installation receipt')
    check_version_id(record.get('version'))
    paths = record.get('paths')
    expected = {recipe['key'], 'dsh_site'} if recipe['kind'] == 'sdk' else {recipe['key']}
    if not isinstance(paths, dict) or set(paths) != expected:
        raise ValueError('Incomplete or unexpected Harness paths')
    for value in paths.values():
        if not isinstance(value, str) or Path(value).is_absolute():
            raise ValueError('Expected a project-relative Harness path')
        if not inside(directory, root / value).exists():
            raise FileNotFoundError(value)
    binary = root / paths[recipe['key']]
    if recipe['kind'] == 'sdk':
        from src.agent.harness.runtime_binding import sdk_identity
        site = (root / paths['dsh_site']).resolve()
        if not binary.resolve().is_relative_to(site):
            raise ValueError('SDK runtime is outside its site-packages')
        sdk_checksum = sdk_identity(site, binary.resolve())
        if 'sdk_sha256' in record and record['sdk_sha256'] != sdk_checksum:
            raise ValueError(f'{name} SDK checksum mismatch')
        record = {**record, 'sdk_sha256': sdk_checksum}
    if not binary.is_file():
        raise FileNotFoundError(binary)
    checksum = digest(binary)
    if not initial and checksum != record.get('binary_sha256'):
        raise ValueError(f'{name} executable checksum mismatch')
    observed = capture([binary, '--version'], timeout=30)
    if not version_matches(observed, record['version']):
        raise ValueError(f'{name} executable version mismatch')
    return {**record, 'binary_sha256': checksum, 'observed_version': observed}


def candidate_receipt(root, name, version):
    root = Path(root).resolve()
    directory = inside(_base(root, name), Path('versions') / check_version_id(version))
    record = read_json(directory / 'installation.json')
    if not isinstance(record, dict) or record.get('version') != version:
        raise ValueError(f'No staged receipt for {name} {version}')
    return _verified(root, name, record, directory)


def health(root, name):
    root = Path(root).resolve()
    base = _base(root, name)
    try:
        raw = read_json(base / 'installation.json')
        if raw is None:
            return {'status': 'missing', 'id': name}
        record = _verified(root, name, raw, base)
    except (OSError, ValueError, TypeError, RuntimeError, subprocess.SubprocessError) as exc:
        return {'status': 'failed', 'id': name, 'message': type(exc).__name__}
    return {'status': 'ready', 'version': record['version'], 'verification': record.get('verification', 'cli_only')}


def _stage_locked(root, env, name, version):
    directory = inside(_base(root, name), Path('versions') / check_version_id(version))
    receipt = directory / 'installation.json'
    if receipt.exists():
        return candidate_receipt(root, name, version)
    directory.mkdir(parents=True, exist_ok=True)
    # Venv scripts and Conda prefixes embed their absolute path. Keep this
    # unique directory in place, and publish only the receipt upon success.
    prefix = Path(tempfile.mkdtemp(prefix='install-', dir=directory))
    try:
        record = install_package(root, name, version, prefix, env=env)
        checked = _verified(root, name, record, prefix, initial=True)
        atomic_json(receipt, checked)
    except BaseException:
        shutil.rmtree(prefix)
        raise
    return checked


def stage(root, env, name, version):
    root = Path(root).resolve()
    with InstallLock(_base(root, name) / '.versions.lock'):
        return _stage_locked(root, env, name, version)


def install(root, env, name):
    """Bootstrap the pin on first install; preserve a previously selected release."""
    root = Path(root).resolve()
    base = _base(root, name)
    active = base / 'installation.json'
    with InstallLock(base / '.versions.lock'):
        if active.exists():
            result = health(root, name)
            if result['status'] != 'ready':
                raise ValueError(f'{name}: managed files changed; inspect the installation before replacing it')
            return {**result, 'reused': True}
        record = _stage_locked(root, env, name, RECIPES[name]['version'])
        atomic_json(active, record)
        return {'status': 'ready', 'version': record['version'], 'verification': record['verification']}


def activate(root, name, version, report_path):
    root = Path(root).resolve()
    base = _base(root, name)
    with InstallLock(base / '.versions.lock'):
        record = candidate_receipt(root, name, version)
        raw = Path(report_path).read_bytes()
        report = json.loads(raw)
        expected = {'schema': 'venus.harness-acceptance.v1', 'harness': name, 'version': version,
                    'binary_sha256': record['binary_sha256'], 'status': 'passed'}
        if 'sdk_sha256' in record:
            expected['sdk_sha256'] = record['sdk_sha256']
        if (not isinstance(report, dict) or any(report.get(k) != v for k, v in expected.items())
                or not all(isinstance(report.get(k), dict) and report[k].get('status') == 'passed' for k in ('offline', 'live'))):
            raise ValueError('Activation requires passing offline and live evidence for this exact binary')
        path = base / 'installation.json'
        old = read_json(path)
        if old is not None:
            previous_record = old
            old = _verified(root, name, old, base)
            if (old['paths'] == record['paths'] and old.get('verification') == 'accepted'
                    and previous_record.get('sdk_sha256') == record.get('sdk_sha256')):
                return old
            old.pop('previous', None)
        accepted = {**record, 'verification': 'accepted', 'acceptance_sha256': hashlib.sha256(raw).hexdigest()}
        # Preserve verified admission for resumable tasks bound to this exact
        # install after a later activation or rollback changes the active receipt.
        atomic_json(base / 'versions' / version / 'installation.json', accepted)
        active = {**accepted, 'previous': old}
        atomic_json(path, active)
        return active


def rollback(root, name):
    root = Path(root).resolve()
    base = _base(root, name)
    path = base / 'installation.json'
    with InstallLock(base / '.versions.lock'):
        active = read_json(path)
        if not isinstance(active, dict) or 'previous' not in active:
            raise ValueError('No previous Harness selection')
        if active['previous'] is None:
            path.unlink()
            return {'id': name, 'status': 'default_resolution'}
        old = _verified(root, name, active['previous'], base)
        atomic_json(path, old)
        return old


def status(root, name):
    root = Path(root).resolve()
    base = _base(root, name)
    active = read_json(base / 'installation.json') or {}
    versions = sorted(p.parent.name for p in (base / 'versions').glob('*/installation.json'))
    previous = active.get('previous') or {}
    return {'id': name, 'pinned': RECIPES[name]['version'], 'active': health(root, name),
            'previous': previous.get('version'), 'staged': versions}
