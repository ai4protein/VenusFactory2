"""Pin the operator-selected native executable for a resumable workload."""
from __future__ import annotations

import hashlib
import os
import platform
import re
import subprocess
from functools import lru_cache
from pathlib import Path

from .contracts import file_hash

BINARY_KEYS = {"codex": "codex_bin", "kimi-code": "kimi_bin", "claude-code": "claude_bin", "deepseek-harness": "dsh_bin"}
PIN_ENV = "VENUS_HARNESS_BINDING"


def signature(path):
    st = path.stat()
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


@lru_cache(maxsize=128)
def _checksum(path, identity):
    value = file_hash(path)
    if signature(path) != identity:
        raise ValueError("Harness changed during verification")
    return value


@lru_cache(maxsize=128)
def _version(path, identity):
    try:
        output = subprocess.run(
            [str(path), "--version"], check=True, capture_output=True, timeout=12,
            env={k: os.environ[k] for k in ("PATH", "HOME", "LANG") if k in os.environ},
        ).stdout.decode(errors="replace")
    except (subprocess.SubprocessError, OSError) as exc:
        raise ValueError("Could not verify the selected Harness version") from exc
    match = re.search(r"\b\d+\.\d+\.\d+(?:[-+.][\w.-]+|(?:a|b|rc)\d+)?", output)
    if not match or signature(path) != identity:
        raise ValueError("Could not verify the selected Harness version")
    return match.group()


@lru_cache(maxsize=16)
def _sdk_digest(manifest):
    result = hashlib.sha256()
    for path, name, identity in manifest:
        result.update(name.encode() + b"\0" + bytes.fromhex(file_hash(path)))
        if signature(path) != identity:
            raise ValueError("DeepSeek SDK changed during verification")
    return result.hexdigest()


def _sdk_identity(site, binary):
    # The SDK launches its bundled runtime from this mounted site-packages.
    arch = {"aarch64": "arm64", "x86_64": "x64"}.get(platform.machine(), platform.machine())
    bundled = site / "deepseek_harness_runtime/runtime" / ("deepseek-harness-sdk-runtime-linux-" + arch)
    if bundled.resolve() != binary or not (site / "deepseek_harness/__init__.py").is_file():
        raise ValueError("Select a matching DeepSeek executable and SDK installation")
    sources = sorted(p for module in ("deepseek_harness", "deepseek_harness_runtime")
                     for p in (site / module).rglob("*.py"))
    return _sdk_digest(tuple((p, str(p.relative_to(site)), signature(p)) for p in sources))


def bind_runtime(harness, runtimes, saved=None):
    """Return a private receipt. Existing receipts take precedence over new defaults."""
    name = harness.removeprefix("expert-")
    key = BINARY_KEYS.get(name)
    if key is None:
        if saved is not None:
            raise ValueError("Stored Harness binding does not match the selected adapter")
        return None
    if saved is not None and (saved.get("schema") != 1 or saved.get("harness") != name):
        raise ValueError("Invalid stored Harness binding")
    paths = runtimes if saved is None else saved["paths"]
    try:
        binary = Path(paths[key]).resolve(strict=True)
        identity = signature(binary)
        checksum = _checksum(binary, identity)
        if saved is not None and checksum != saved["binary_sha256"]:
            raise ValueError("Pinned Harness has changed. Restore its verified installation to resume.")
        version = _version(binary, identity) if saved is None else saved["version"]
        binding = {"schema": 1, "harness": name, "version": version, "binary_sha256": checksum, "paths": {key: str(binary)}}
        if key == "dsh_bin":
            site = Path(paths["dsh_site"]).resolve(strict=True)
            binding["paths"]["dsh_site"] = str(site)
            binding["sdk_sha256"] = _sdk_identity(site, binary)
    except (KeyError, OSError) as exc:
        raise ValueError("The selected Harness installation is unavailable") from exc
    if saved is not None and saved != binding:
        raise ValueError("Pinned Harness has changed. Restore its verified installation to resume.")
    return binding


def bind_goal(installation, goal, state, runtimes):
    """Keep the CLI/cluster receipt in operator storage, outside the supplied project."""
    import json
    from agent.rsi.engine.storage import atomic_json, file_lock
    from .contracts import digest

    harness = state["definition"]["profile"]["harness"]
    if harness.removeprefix("expert-") not in BINARY_KEYS:
        return None
    goal = Path(goal).resolve()
    identity = digest([str(goal), goal.stat().st_ino, state["definition_sha256"]])
    base = Path(installation) / "runtime/local/state/harness-bindings"
    receipt = base / (identity + ".json")
    with file_lock(base / (identity + ".lock")):
        saved = json.loads(receipt.read_text()) if receipt.exists() else None
        runtime = bind_runtime(harness, runtimes, saved)
        if saved is None:
            atomic_json(receipt, runtime)
    return runtime
