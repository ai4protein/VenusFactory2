"""Section-local links for repeated results. Keep the original provider receipts intact."""
from __future__ import annotations

import hashlib
import re


def components(groups):
    """Yield the earliest position and all its keys, including late bridges."""
    parents = list(range(len(groups)))
    first = {}

    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for index, keys in enumerate(groups):
        for key in keys:
            a = root(first.setdefault(key, index))
            b = root(index)
            parents[max(a, b)] = min(a, b)
    linked = {}
    for index, keys in enumerate(groups):
        linked.setdefault(root(index), set()).update(keys)
    return linked.items()


def reference_keys(aliases) -> list[str]:
    """Avoid a second copy of every provider URL in the session checkpoint."""
    return sorted(
        hashlib.sha256(f"{kind}\0{value}".encode()).hexdigest()
        for kind, value in aliases if kind in {"doi", "pmid", "url"}
    )


def _aligned(rows, groups):
    # Legacy checkpoints and supplied context have no reliable identifiers.
    # Keep those rows separate. Never extract identifiers from generated prose.
    if not isinstance(groups, list) or len(groups) != len(rows):
        return [[] for _ in rows]
    return [
        group if isinstance(group, list) and all(
            isinstance(key, str) and re.fullmatch("[0-9a-f]{64}", key) for key in group
        ) else []
        for group in groups
    ]


def merge_section(rows, identities, incoming, keys):
    """Deduplicate only attributed records within a single section."""
    combined = [*rows, *incoming]
    linked = _aligned(rows, identities) + _aligned(incoming, keys)
    merged, aliases = [], []
    for position, group in components(linked):
        merged.append(combined[position])
        aliases.append(sorted(group))
    return merged, aliases
