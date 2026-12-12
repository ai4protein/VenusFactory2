"""Replaceable research execution adapters, independent of scientific mode and LLM."""

from pathlib import Path

# Frozen auditors import each other with their historical package names.
# Expose the trusted sibling lazily. Runtime-only sandboxes omit the archive.
_SNAPSHOT_ROOT = Path(__file__).resolve().parent.parent / "harness_archive"
if not _SNAPSHOT_ROOT.is_symlink() and _SNAPSHOT_ROOT.is_dir():
    __path__.append(str(_SNAPSHOT_ROOT))

from .contracts import Budget, ModelBinding, Profile, Task
from .registry import HarnessRegistry, builtin_registry

__all__ = ["Budget", "ModelBinding", "Profile", "Task", "HarnessRegistry", "builtin_registry"]
