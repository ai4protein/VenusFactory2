"""Replay external outcomes without rewriting the collection-time scorer."""
from __future__ import annotations

import json
from math import isfinite, ulp

from . import screen_directed as source


def compare(expected, stored, path=()):
    """Permit a single representable step only for finite standard errors."""
    if type(expected) is not type(stored):
        raise ValueError(("type", path))
    if isinstance(expected, dict):
        if expected.keys() != stored.keys():
            raise ValueError(("keys", path))
        return sum(compare(value, stored[k], (*path, k)) for k, value in expected.items())
    if isinstance(expected, list):
        return sum(compare(x, y, (*path, i)) for i, (x, y) in enumerate(zip(expected, stored, strict=True)))
    if type(expected) is float and not (isfinite(expected) and isfinite(stored)):
        raise ValueError(("nonfinite", path))
    if expected == stored:
        return 0
    if type(expected) is float and path[-1:] == ("se",) and min(expected, stored) > 0:
        if abs(expected-stored) <= min(ulp(expected), ulp(stored)):
            return 1
    raise ValueError(("mismatch", path))


def main():
    base = source.t.BASE / "external"
    paths, _ = source.t.run()
    rows = json.loads((base / "cohorts.json").read_bytes())["rows"]
    expected = {str(y): source.analyze([r for r in rows if r["year"] == y], paths) for y in (2017, 2018)}
    changed = compare(expected, json.loads((base / "directed.json").read_bytes()))
    print("Matched both annual transfers. Last-bit standard error differences:", changed)


if __name__ == "__main__":
    main()
