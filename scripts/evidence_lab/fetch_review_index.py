"""Collect 2009 PubMed indexing metadata, retaining only the bibliographic projection."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.evidence_lab import fetch_mesh_records as api


def identity(folder):
    path = folder/"identifiers.json"
    periods = [q.replace("2008", "2009") for q in api.QUARTERS]
    union = set()
    for period in periods + ["2009"]:
        name = folder/(period[:7].replace("/", "-")+".json")
        limit = 9999 if period in periods else 0
        if not name.exists():
            def select(raw):
                v = json.loads(raw)["esearchresult"]
                return dict(period=period, total=int(v["count"]), ids=v["idlist"])
            params = dict(retmode="json", term=api.QUERY.format(period=period), retmax=limit)
            api.save(name, api.encoded(api.fetch(folder, "esearch", params, select)))
        row = api.read(name)
        values = row["ids"]
        if (row["period"] != period or len(values) != min(limit, row["total"])
                or len(values) != len(set(values)) or row["total"] < 1
                or any(not x.isascii() or not x.isdecimal() or x.startswith("0") for x in values)
                or limit and row["total"] > limit):
            raise ValueError("Invalid quarterly search")
        union.update(values)
    if len(union) != row["total"]:
        raise ValueError("Inconsistent annual total")
    api.save(path, api.encoded(sorted(union, key=int)))


def acquire(folder):
    folder.mkdir(exist_ok=True, parents=True)
    identity(folder)
    # With the complete identifier file present, the common projection and
    # transport read that list without issuing any earlier-year searches.
    api.acquire(folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    acquire(parser.parse_args().folder)
