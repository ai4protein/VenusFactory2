"""Verify a pinned repository snapshot before importing any of its code."""
from collections.abc import Callable, Mapping
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path

from . import _SNAPSHOT_ROOT


def verified_auditor(folder: str, manifest: Mapping[str, str], digest: Callable[[Path], str]):
    # Folder and manifest are constants in the version-specific audit modules.
    if not folder.startswith("_legacy_") or not folder.isidentifier():
        raise ValueError("Unknown historical verifier")
    root = _SNAPSHOT_ROOT / folder
    if _SNAPSHOT_ROOT.is_symlink() or root.is_symlink() or not root.is_dir():
        raise ValueError("Missing historical verifier capsule")
    if {p.relative_to(root).as_posix() for p in root.rglob("*.py")} != set(manifest):
        raise ValueError("Historical verifier capsule layout changed")
    for name, expected in manifest.items():
        path = root / name
        if any(p.is_symlink() for p in (path, *path.parents)) or digest(path) != expected:
            raise ValueError("Historical verifier source changed")

    package = f"{__package__}.{folder}"
    spec = find_spec(package)
    if spec is None or not spec.origin or Path(spec.origin).resolve() != root / "__init__.py":
        raise ValueError("Unexpected historical verifier location")
    return import_module(f"{package}.harness.native_expert_audit").audit_native_expert
