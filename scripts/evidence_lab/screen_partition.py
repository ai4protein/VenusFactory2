"""Group screening reviews and separate article pools without consulting outcomes."""
from __future__ import annotations

import csv
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import re


def _source(value):
    """DOI links and bare identifiers denote the same source. Missing is not a key."""
    if not value:
        return None
    return re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", value.strip().casefold()) or None


def _stem(name):
    """Preserve multi-part names. Strip the year and any disambiguator only."""
    return re.sub(r"_(?:19|20)\d{2}(?:[_-]?[a-z0-9]+)?$", "", name.casefold())


def _article(value):
    match = re.fullmatch(r"(?:https?://openalex\.org/)?w([0-9]+)", value.strip(), flags=re.I)
    if not match:
        raise ValueError("Invalid OpenAlex work identifier")
    return "W" + match[1]


def _read_reviews(root):
    """Load only source identifiers and candidate IDs, never scores or eligibility text."""
    pools = {}
    sources = {}
    for directory in sorted(Path(root).iterdir()):
        if not directory.is_dir():
            continue
        key = directory.name
        metadata = json.loads((directory / "metadata.json").read_bytes())
        if metadata.get("key", key) != key:
            raise ValueError("Review key mismatch")
        sources[key] = (_stem(key), _source(metadata.get("publication", {}).get("doi")),
                        _source(metadata.get("data", {}).get("doi")))
        with (directory / "labels.csv").open(encoding="utf-8-sig", newline="") as stream:
            rows = csv.reader(stream)
            pos = next(rows).index("openalex_id")
            work = [_article(row[pos]) for row in rows]
        if not work or len(set(work)) != len(work):
            raise ValueError("Empty candidate list or repeated work within a review")
        pools[key] = set(work)
    return pools, sources


def families(raw: Path) -> dict[str, str]:
    """Use all reviews as potential links, before any downstream eligibility filter."""
    pools, sources = _read_reviews(raw)
    parent = {name: name for name in pools}

    def find(name):
        while parent[name] != name:
            parent[name] = parent[parent[name]]
            name = parent[name]
        return name

    for left, right in combinations(pools, 2):
        same_source = any(a and a == b for a, b in zip(sources[left], sources[right], strict=True))
        a, b = pools[left], pools[right]
        # Integer comparison keeps the inclusive 20% boundary exact.
        if same_source or len(a & b) * 5 >= min(len(a), len(b)):
            first, second = sorted((find(left), find(right)))
            parent[second] = first
    return {name: find(name) for name in pools}


def partition(pools: dict[str, list[str]], mapping: dict[str, str]) -> dict:
    """Assign eligible families once. Remove all occurrences spanning those families.

    The caller records subsequent eligibility losses without reassigning reviews.
    A family key remains fixed even if its namesake review was ineligible.
    """
    groups = [f"g{i}-{role}" for i in range(1, 5) for role in ("gate", "audit", "feedback")]
    if not pools.keys() <= mapping.keys():
        raise ValueError("Missing review family")
    eligible = {mapping[name] for name in pools}
    order = sorted(eligible, key=lambda key: sha256(("vf-screen-v1|" + key).encode()).digest())
    development = len(order) * 3 // 5  # The final ceil(40%) are reserved.
    assignment = {key: groups[i % len(groups)] if i < development else "test"
                  for i, key in enumerate(order)}

    first_family = {}
    shared = set()
    for name, works in pools.items():
        family = mapping[name]
        for raw_id in works:
            work = _article(raw_id)
            if first_family.setdefault(work, family) != family:
                shared.add(work)

    result = {}
    for name in sorted(pools):
        family = mapping[name]
        # Preserve the input spelling so callers can filter their own rows directly.
        drop = sorted({work for work in pools[name] if _article(work) in shared})
        result[name] = {"family": family, "group": assignment[family], "drop": drop}
    return result
