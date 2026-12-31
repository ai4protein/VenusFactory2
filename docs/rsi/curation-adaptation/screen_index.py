"""Prior article inventory for anonymous editorial tasks. Invoke before scoring."""
from collections import Counter
import json
import os
from pathlib import Path
import sys

import index_inputs as i

PINS = {
    "metadata_only.py": "c8cc781bbd4d7b94fa8a5a9a20eab17f1d7ecacdad230ed80af92386aff2f6c2",
    "identity_scan.py": "654bf642a0e848ba3c6bcd02dc53b8233e51303957f1463901d1398cd1cd80fd",
    "exclusions.py": "6607b961daca93a2b0402ba8c6fafda991efe0db4bbc6182641ca56d0435b3e6",
    "reading.py": "d6dff78a8c253e75d72c9866c899de44944fadbfb9e95a3130e378a1dd023243",
    "admission.py": "8e292309ee274b11ac84df1bb14c23086b7d24c9757552fc39977371b7d47dd3",
    "corpus.py": "e3d4790a72f746f79cf1221c76ea5ef4e62996a1ea5f48f8c8ed5442851c5074",
    "identity_scan.json": "85b2e4fb62275b1eccca156e94bb6cebfd7a8871d6faaf1722e6dfe4df29dc8d",
}
ORDER = ("duplicate", "catalogue", "first_input", "second_input", "additional",
         "citation_frame", "citation_pilot", "citation_articles", "citation_references")
SOURCES = ("COVERAGE.md", "INTAKE.md", "index_inputs.py", "screen_index.py", "test_screen_index.py")
PLAN = i.HERE / "identities.lock"
REPORT = i.HERE / "identities.json"


def setup():
    root = Path(os.environ.get("VF2_LITERATURE_INVENTORY", i.HERE.parents[2]))
    i.need(root.is_absolute() and root.resolve() == root, "inventory path")
    directory = root / "docs" / "rsi" / "reference-linkage"
    for name, value in PINS.items():
        i.read(directory / name, value)
    sys.path.insert(0, str(directory))
    try:
        import metadata_only as stage
        import reading
    finally:
        del sys.path[0]
    i.need(stage.HERE == directory)
    stage.protection()
    return stage, reading


def specification():
    files = {k: i.sha(i.read(i.HERE / k)) for k in SOURCES}
    i.need(files["COVERAGE.md"] == i.PROTOCOL)
    return i.pack(dict(files=files, order=ORDER, prior=PINS, abstract=i.BIO,
                       article=i.TREE, records=i.MANIFEST, mapping=i.MAPPING, numbers=i.NUMBERS,
                       conversion=i.CONVERSION, partitions=i.SIZES))


def observed(stage, reading, records):
    tags = {v for r in records for v in r["keys"]}
    ids = {r["number"] for r in records}
    ex = stage.ex
    add = stage.admission.earlier_catalogues(ex.probes(tags, ids))
    before = ex.abstracts.verify(stage.admission.PUBMED)
    extras = ex.earlier_hits(tags, ids, add, before)
    del add
    _, documents, pilot, listing = stage.load_inputs()
    pilot_keys = pilot[0]
    sources = {k for q in listing for k in reading.record_tags(q)}
    sources.update(k for r in documents if r["state"] == "parsed" for k in r["source"]["keys"])
    references = {k for r in documents if r["state"] == "parsed" for t in r["refs"] for k in t["keys"]}
    frame = ex.initial()
    cache, authors, info = stage.scan.previous(tags)
    i.need(info == json.loads(i.read(stage.HERE / "identity_scan.json", PINS["identity_scan.json"]))["index"])
    i.need(len(documents) == 445 and len(listing) == 542 and len(authors) > 0)
    cache.update(additional=extras, citation_frame=frame & tags, citation_pilot=pilot_keys & tags,
                 citation_articles=sources & tags, citation_references=references & tags)
    i.need(set(cache) == set(ORDER[1:]) and all(vals <= tags for vals in cache.values()))
    return cache, info


def screen(rows, history):
    i.need(set(history) == set(ORDER[1:]), "coverage")
    occurrences = Counter()
    for x in rows:
        i.need(x["group"] in i.PARTS and x["keys"] and len(x["keys"]) == len(set(x["keys"])))
        occurrences.update(x["keys"])
    found = dict(duplicate={k for k, n in occurrences.items() if n > 1}, **history)
    saved = []
    for row in rows:
        matches = {k: sorted(set(row["keys"]) & found[k]) for k in ORDER}
        reasons = [k for k in ORDER if matches[k]]
        saved.append(dict(**row, reasons=reasons, matches=matches, reason=reasons[0] if reasons else "retained"))
    report = {}
    for name in (*i.PARTS, "pooled"):
        part = [r for r in saved if name in ("pooled", r["group"])]
        total = len(part)
        flow = {k: sum(z["reason"] == k for z in part) for k in (*ORDER, "retained")}
        marginal = {k: sum(k in z["reasons"] for z in part) for k in ORDER}
        aliases = Counter(v[0] for z in part for v in set().union(*z["matches"].values()))
        multiple = sum(len(z["reasons"]) > 1 for z in part)
        i.need(sum(flow.values()) == total and all(flow[k] <= marginal[k] for k in ORDER))
        report[name] = dict(n=total, first=flow, hits=marginal, identity_matches=dict(aliases), multiple=multiple)
    unique = [k for z in saved if z["reason"] == "retained" for k in z["keys"]]
    i.need(len(set(unique)) == len(unique))
    return saved, report


def run(args):
    if args == ["--plan"]:
        i.need(not REPORT.exists() and not (i.home() / "eligibility.json").exists())
        data = specification()
        i.store(PLAN, data, True)
        print("plan", i.sha(data))
        return
    i.need(len(args) == 2 and args[0] in ("--screen", "--verify"))
    create = args[0] == "--screen"
    roster = i.home() / "eligibility.json"
    i.need(i.read(PLAN, args[1]) == specification())
    if create:
        i.need(not roster.exists() and not REPORT.exists(), "existing review")
    source, reader = setup()
    rows = i.index(reader.tags)
    found, inventory = observed(source, reader, rows)
    keep, flow = screen(rows, found)
    digest = i.sha(i.pack(keep))
    summary = dict(plan=args[1], inventory=inventory, counts=flow, roster=digest, rows=len(keep))
    i.store(roster, i.pack(keep), create)
    i.store(REPORT, i.pack(summary), create)
    for name in (*i.PARTS, "pooled"):
        print(name, flow[name]["first"], "multiple", flow[name]["multiple"])
    print(args[0], len(keep), "roster", digest, "summary", i.sha(i.read(REPORT)))


if __name__ == "__main__":
    run(sys.argv[1:])
