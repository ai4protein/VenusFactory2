"""Optional, pinned Harness clients. Installation never invokes an LLM."""
from __future__ import annotations

import os
import platform
import re
from pathlib import Path
from urllib.parse import quote

from .assets import download, extract, fetch_json
from .common import inside, read_json
from .system import node_runtime


RECIPES = {
    'deepseek-harness': {'kind': 'sdk', 'package': 'deepseek-harness-sdk', 'key': 'dsh_bin',
                         'source': 'https://github.com/deepseek-ai/deepseek-harness'},
    'codex': {'kind': 'npm', 'package': '@openai/codex', 'key': 'codex_bin',
              'source': 'https://developers.openai.com/codex/cli/'},
    'claude-code': {'kind': 'npm', 'package': '@anthropic-ai/claude-code', 'key': 'claude_bin',
                    'source': 'https://code.claude.com/docs/en/setup'},
    'kimi-code': {'kind': 'release', 'key': 'kimi_bin',
                  'source': 'https://github.com/MoonshotAI/kimi-code'},
}


_pins = read_json(Path(__file__).resolve().parents[2] / 'configs/harness/versions.json')
if not isinstance(_pins, dict) or _pins.keys() != RECIPES.keys():
    raise ValueError('Invalid Harness version manifest')
for _name, _recipe in RECIPES.items():
    _recipe['version'] = _pins[_name]


VERSION_ID = re.compile(r'[0-9]+\.[0-9]+\.[0-9]+(?:(?:a|b|rc)[0-9]+)?', re.ASCII)


def check_version_id(version):
    if not isinstance(version, str) or len(version) > 48 or not VERSION_ID.fullmatch(version):
        raise ValueError('Expected an exact numeric release version, optionally followed by a, b or rc')
    return version


def version_matches(output, version):
    def normalized(token):
        return token.lower().replace('alpha', 'a').replace('beta', 'b').replace('-', '').replace('.rc.', 'rc').replace('rc.', 'rc').replace('a.', 'a').replace('b.', 'b')
    tokens = re.findall(r'(?<![\w.])v?(\d+\.\d+\.\d+[\w.+-]*)', output, re.ASCII)
    return normalized(version) in [normalized(token) for token in tokens]


def install_package(root, name, version, base, env):
    recipe = {**RECIPES[name], 'version': version}
    paths = {}
    if recipe['kind'] == 'sdk':
        python = env.create(base / 'env', '3.12')
        env.pip(python, recipe['package'] + '==' + recipe['version'])
        env.run([python, '-c', 'from deepseek_harness import DeepSeekHarness'])
        sites = list((base / 'env/lib').glob('python*/site-packages'))
        if len(sites) != 1:
            raise ValueError('Unexpected DeepSeek SDK environment layout')
        site = sites[0]
        arch = {'x86_64': 'x64', 'aarch64': 'arm64'}[platform.machine()]
        binary = site / f'deepseek_harness_runtime/runtime/deepseek-harness-sdk-runtime-linux-{arch}'
        paths['dsh_site'] = str(site.relative_to(root))
    elif recipe['kind'] == 'npm':
        node, npm = node_runtime(root)
        env.run([npm, 'install', '--prefix', base, '--no-audit', '--no-fund', '--save-exact',
                 '--registry=https://registry.npmjs.org', recipe['package'] + '@' + recipe['version']],
                extra_env={'PATH': str(node.parent) + os.pathsep + os.environ.get('PATH', '')})
        # The sandbox mounts a native executable, not an npm shim requiring host Node.
        candidates = []
        for p in (base / 'node_modules').rglob('*'):
            if p.is_file() and not p.is_symlink() and p.name in ('codex', 'claude', 'claude.exe'):
                with p.open('rb') as f:
                    if f.read(4) == b'\x7fELF':
                        candidates.append(p)
        canonical = base / 'node_modules/@anthropic-ai/claude-code/bin/claude.exe'
        if name == 'claude-code' and canonical in candidates:
            candidates = [canonical]
        if len(candidates) != 1:
            raise ValueError(f'{name}: expected one native runtime, found {len(candidates)}')
        binary = candidates[0]
    else:
        tag = '@moonshot-ai/kimi-code@' + recipe['version']
        release = fetch_json('https://api.github.com/repos/MoonshotAI/kimi-code/releases/tags/' + quote(tag, safe=''))
        arch = {'x86_64': 'x64', 'aarch64': 'arm64'}[platform.machine()]
        filename = f'kimi-code-linux-{arch}.zip'
        assets = {a['name']: a for a in release['assets']}
        asset = assets[filename]
        metadata_digest = asset.get('digest') or ''
        if re.fullmatch(r'sha256:[a-f0-9]{64}', metadata_digest):
            expected = metadata_digest.split(':')[1]
        else:
            checksum = download(assets[filename + '.sha256']['browser_download_url'],
                                base / (filename + '.sha256'), max_bytes=4096)
            expected = checksum.read_text().split()[0]
        if not re.fullmatch(r'[a-fA-F0-9]{64}', expected):
            raise ValueError('Kimi release has no valid SHA256')
        size = asset['size']
        if type(size) is not int or not 0 < size <= 2**30:
            raise ValueError('Invalid Kimi release archive size')
        # Failed installs discard their prefixes; the version directory retains verified download progress.
        archive = download(asset['url'] + '?download=1', inside(root, base.parent / 'downloads' / filename),
                           expected=expected.lower(), max_bytes=size, range_size=1024 * 1024,
                           accept='application/octet-stream')
        if not (base / 'package').exists():
            extract(archive, base / 'package')
        matches = [p for p in (base / 'package').rglob('kimi') if p.is_file()]
        if len(matches) != 1:
            raise ValueError('Unexpected Kimi release layout')
        binary = matches[0]
    inside(base, binary).chmod(binary.stat().st_mode | 0o111)
    paths[recipe['key']] = str(binary.relative_to(root))
    return {'id': name, **recipe, 'paths': paths, 'verification': 'cli_only', 'llm_requests': 0}
