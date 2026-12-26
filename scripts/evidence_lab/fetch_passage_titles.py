"""Acquire PubMed titles for the two pinned passage judgment rosters."""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path

from scripts.evidence_lab import fetch_mesh_records as api, passage_panel as panel


def projection(raw):
    out = {}
    for article in api.xml.fromstring(raw).findall("PubmedArticle/MedlineCitation"):
        pid = article.findtext("PMID")
        title = article.find("Article/ArticleTitle")
        if not pid or pid in out:
            raise ValueError("Missing or duplicate identifier")
        out[pid] = "".join(title.itertext()) if title is not None else ""
    return out


def acquire(folder):
    prior, _, _ = panel._history(folder.parent/"expert-validation")
    requested, previous = set(), set()
    for source, topics in panel.SOURCES.values():
        raw, text = ((folder/k).read_bytes() for k in (source, topics))
        if sha256(raw).hexdigest() != panel.HASHES[source] or sha256(text).hexdigest() != panel.HASHES[topics]:
            raise ValueError("Unexpected topic source")
        roster, previous, _ = panel._roster(raw, panel._queries(text), prior, previous)
        requested.update(pid for group in roster.values() for pid in group)
    ids = sorted(requested, key=int)
    titles = folder/"titles"
    titles.mkdir(exist_ok=True)
    files = {}
    for j in range(0, len(ids), panel.PAGE):
        batch = ids[j:j+panel.PAGE]
        path = titles/f"{j//panel.PAGE:04d}.json"
        if not path.exists():
            result = api.fetch(folder, "efetch", dict(id=",".join(batch), retmode="xml"), projection)
            if not set(result) <= set(batch):
                raise ValueError("Unrequested identifier")
            api.save(path, api.encoded(result))
        if not set(api.read(path)) <= set(batch):
            raise ValueError("Inconsistent cache")
        files[path.name] = sha256(path.read_bytes()).hexdigest()
    api.save(folder/"pages.json", api.encoded(files))
    print(len(ids), "identifiers requested in", len(files), "pages")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    acquire(parser.parse_args().folder)
