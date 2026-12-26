"""Regenerate the historical development panel from the pinned BioASQ source."""
from __future__ import annotations

import argparse
from hashlib import sha256
import gzip
import json
from pathlib import Path

from . import attribution_corpus as old, relish_corpus as external

BASE = Path(__file__).resolve().parents[2]/"docs/rsi/decision-memory"


def row(question, candidates):
    if sorted(x["rank"] for x in candidates) != list(range(1, old.POOL+1)):
        raise ValueError("Unexpected historical ranks")
    # Neutral order. The provider's score, editorial labels and PMID do not
    # enter any of the five portable rankers.
    key = question["topic"]
    ordered = sorted(candidates, key=lambda c: sha256(f"vf-dev|{key}|{c['rank']}".encode()).digest())
    keys = [old._keys(c) for c in ordered]
    matrix = external.ranks(question["query"], [k[2] for k in keys])
    match = old._matcher(question["gold"])
    items = [[*coords, 0 if (m := match(k)) is None else m+1]
             for coords, k in zip(zip(*matrix, strict=True), keys, strict=True)]
    # The provider ranking is an additional historical reference only.
    hits = len({item[-1] for c, item in zip(ordered, items, strict=True) if c["rank"] <= 10} - {0})
    return dict(topic=key, family=question["family"], items=items, provider_hits=hits)


def build(path):
    expected, selected, meta = old._inventory(path)
    seen, rows = set(), []
    with gzip.open(path / old.RANKINGS, "rt", encoding="utf8") as src:
        for raw in map(json.loads, src):
            x = raw["question_id"]
            if x in seen or x not in expected or raw["provider"] != "elicit":
                raise ValueError("Changed corpus")
            seen.add(x)
            if x in selected:
                rows.append(row(selected[x], raw["candidates"]))
    if seen != expected or len(rows) != 673 or len({r["family"] for r in rows}) != 570:
        raise ValueError("Missing historical rows")
    return dict(source=meta["sha256"], methods=list(external.METHODS),
                rows=sorted(rows, key=lambda r: r["topic"]))


def write(base, panel):
    base.mkdir(parents=True, exist_ok=True)
    file = base/"development.json"
    data = (json.dumps(panel, sort_keys=True, separators=(",", ":"))+"\n").encode()
    if file.exists():
        if file.read_bytes().replace(b"\r\n", b"\n") != data:
            raise ValueError("Changed panel")
    else:
        with file.open("xb") as stream:
            stream.write(data)
    return sha256(data).hexdigest()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path", type=Path)
    print(write(BASE, build(cli.parse_args().path)))
