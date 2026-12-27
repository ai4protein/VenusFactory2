"""Check earlier exposures without reading or traversing any outcome directory."""
from pathlib import Path
import sys, json
from contextlib import redirect_stdout
from io import StringIO

import review_index as index
from tally import ROOT, need, wire, digest, protect

WORDS = ROOT.parent / "author_words"
ATTENTION = ROOT.parent / "attention"
WORDS_LOCK = "63929df83cdaeca2c95511fa8986da3b9c95c96c7f10e3c658b5a27cddf08e21"
ATTENTION_LOCK = "073e8c3d627473e16e69aab67695901c54ae80dcc1d03394995c2e5fa145855e"
PUBLIC = ROOT / "eligibility.json"
QUEUES = index.PRIVATE / "queues.json"


def earlier():
    sys.path.insert(0, str(WORDS))
    import blind_collect as collection
    import grouping
    import screen_checks as checks
    import commitments

    need(digest(grouping.REPORT.read_bytes()) == WORDS_LOCK, "keyword assessment")
    with redirect_stdout(StringIO()):
        data, hist = collection.eligible()
        cells, inventory = collection.roster.census(False)
    pin = checks.bind(hist)
    need(wire(data) == collection.SEAL.read_bytes(), "earlier membership")
    checks.validate_local()
    records = {}
    previous = set().union(*cells.values())
    need(len(previous) == 45784, "older annual union")
    accepted = [r for r in collection.logs() if "projection" in r]
    for (topic, year, ids), row in zip(collection.groups(), accepted, strict=True):
        name = digest(collection.address(ids).encode())
        path = collection.FEATURES / (name+".json")
        need(not path.is_symlink() and row["query"] == name, "metadata source")
        raw = path.read_bytes()
        need(digest(raw) == row["projection"], "earlier projection")
        docs = json.loads(raw)
        need([r["number"] for r in docs] == ids and wire(docs) == raw, "earlier order")
        for r in docs:
            key = r["number"]
            need(key not in records and key in previous, "earlier coverage")
            records[key] = topic, year, r
    need(len(records) == 35509, "source incomplete")
    parts, stats = grouping.plan(records, hist)
    stats["independent"] = checks.disjoint(records,parts,stats)
    stats["coverage"] = checks.flow(records,hist,stats)
    old = dict(plan=collection.MASK, earlier=pin, receipts=digest(collection.PUBLIC.read_bytes()), **stats)
    need(not stats["eligible"] and wire(old) == grouping.REPORT.read_bytes(), "previous capacity drift")
    ids, titles, dois, probes = hist
    links = set()
    abstracts = set()
    for _, _, row in records.values():
        if row["title"]:
            titles.add(bytes.fromhex(row["title"]))
        if row["abstract"]:
            abstracts.add(row["abstract"])
        dois.update(row["dois"])
        links.update(row["links"])
    probe_data = (ATTENTION/"examples_private.json").read_bytes()
    need(digest(probe_data) == ATTENTION_LOCK and len(set(json.loads(probe_data))) == 82, "example exclusion")
    expanded = set(probes) | set(json.loads(probe_data))
    history = (*ids, previous, links)
    summary = dict(keyword_capacity=WORDS_LOCK, annual=digest(wire(inventory)),
                   before=pin, attention=ATTENTION_LOCK,
                   previous_numbers=[commitments.fingerprint(s) for s in history],
                   titles=commitments.fingerprint(titles), abstracts=commitments.fingerprint(abstracts),
                   dois=commitments.fingerprint(dois), probes=commitments.fingerprint(expanded))
    return (history, titles, abstracts, dois, expanded), summary

def reconcile(hist, provenance, record):
    cells = index.census(False)
    selection, study = index.screen(cells, hist[0], hist[4])
    summary = dict(plan=index.PLAN, search=digest(index.REPORT.read_bytes()),
                   history=provenance, membership=digest(wire(selection)), **study)
    if record:
        protect(PUBLIC, wire(summary))
        protect(QUEUES, wire(selection))
    need(PUBLIC.read_bytes() == wire(summary) and QUEUES.read_bytes() == wire(selection), "inventory drift")
    print(study["distinct"], study["repeated"], study["totals"])
    print({k:len(v) for k,v in selection.items()})
    return selection


if __name__ == "__main__":
    need(sys.argv[1:] in (["--record"], ["--verify"]), "mode")
    history, provenance = earlier()
    reconcile(history, provenance, sys.argv[1] == "--record")
