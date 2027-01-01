"""Seal and verify an outcome-blind allocation using local bibliographic archives."""
from collections import Counter
import sys

import version_check as independent
import versions as v
from versions import HERE, digest, fetch, pack, publish, read, require, vault

PREVIOUS = HERE.parent / "return-evidence"
IMPORTS = "e9c9eff568f91d5ac461bfa923f996114f67c11f8f9db2a206276962360f2f33"
SAMPLE = "d0318f6ff2a332a3510398ade11014aa4ce91460ae100d7b0a7090591ee6fecc"
PREP = HERE / "intake_names.lock"
COUNT = HERE / "intake.json"
CODE = ("INTAKE.md", "source.json", "versions.py", "version_check.py", "intake.py", "test_intake.py",
        "INVENTORIES.md", "test_inventory.py")
EARLIER = ("allocate_records.py", "study_sample.py", "prior_pool.py", "archive_client.py")


def plan():
    read(HERE / "source.json", v.RECEIPT)
    fetch(PREVIOUS / "sampling.json", SAMPLE)
    fetch(PREVIOUS / "imports.lock", IMPORTS)
    return pack(dict(source=v.SOURCE, previous=SAMPLE, protection=IMPORTS,
                     code={f: digest(read(HERE / f)) for f in CODE},
                     previous_code={f: digest(read(PREVIOUS / f)) for f in EARLIER}))


def prepare():
    """Import previous checks once. Retain the full inventory including unused records."""
    sys.path.insert(0, str(PREVIOUS))
    import allocate_records as earlier
    require(earlier.HERE == PREVIOUS and earlier.contract() == read(earlier.LOCK, IMPORTS),
            "Historical check changed")
    prev = earlier.sample
    step = prev.history.previous.prior.screen_index
    stage, reader = step.setup()
    report = fetch(prev.TABLE, SAMPLE)
    panel = fetch(prev.home() / "allocation.json", report["private"])
    require(len(panel["records"]) == report["flow"]["total"]["input"] == 28545, "Incomplete earlier intake")
    require(len(panel["roster"]) == 1831, "Incomplete assignments")
    return prev, stage, reader, panel["records"]


def inventory(current, prev, stage, reader, rows):
    data = prev.old()
    need = ("identities", "expanded", "additional", "web", "common_edit")
    require(set(data) == set(need) | {"venues", "people"}, "Prior coverage")
    names = prev.screen.SOURCE
    require(len(names) == len(need) and set(names.values()) == set(need), "Previous aliases")
    prior = {public: set(data[key]) for public, key in names.items()}
    prior["previous_intake"] = {k for r in rows for k in r["keys"]}
    # The older catalogues index titles, publication links and MED identifiers
    # separately. Only the earlier intake contains observed MED identifiers.
    query = [dict(keys=r["keys"], numbers=[]) for r in current]
    query.extend(dict(keys=r["keys"], numbers=r["numbers"]) for r in rows)
    earlier, counts = prev.history.previous.prior.historical.history(query, stage, reader)
    require(not set(prior).intersection(earlier), "Duplicate source")
    require(set(earlier) == set(prev.screen.HISTORY), "Historical completeness")
    prior.update(earlier)
    require(all(isinstance(s, set) for s in prior.values()), "Wrong index")
    return prior, counts


def project(raw, tag):
    groups = v.group(raw)
    check = independent.regroup(raw, v.columns(raw))
    versions = sum(map(len, groups.values()))
    require(groups.keys() == check.keys() and versions == 86083, "Record count")
    require(sum(r.version == 1 for group in groups.values() for r in group) == 35993, "First versions")
    work = []
    for dep, lines in groups.items():
        row = v.represent(lines, tag)
        require(row == independent.record(check[dep], tag), "Alias or field check")
        work.append(row)
    require(len(work) == len({r["key"] for r in work}), "Record identity collision")
    return work, dict(rows=versions, deposits=len(groups), version_counts=dict(sorted(Counter(
        str(len(lines)) for lines in groups.values()).items())))


def evaluate(pin):
    require(read(PREP, pin) == plan(), "Source changed")
    prev, stage, reader, rows = prepare()
    items, dimensions = project(v.source(), reader.tags)
    print("Both source readers agree on", dimensions["rows"], "rows", flush=True)
    old, counts = inventory(items, prev, stage, reader, rows)
    print("Compared", len(old), "earlier sources", flush=True)
    retained, flow = v.eligible(items, old)
    roster, status = v.assign(retained)
    independent.verify(items, old, roster, flow, status)
    require(status["total"] == flow["first"]["retained"], "Study size")
    return pack(roster), dict(plan=pin, source=dimensions, prior=counts, flow=flow, sample=status)


def run(args):
    require(args and args[0] in ("--plan", "--record", "--check"), "Specify operation")
    path = vault() / "groups.json"
    if args[0] != "--check":
        require(not path.exists() and not COUNT.exists(), "Earlier record")
    if args == ["--plan"]:
        print("intake seal", publish(PREP, plan(), True))
        return
    require(len(args) == 2 and args[0] != "--plan", "Expected the intake digest")
    create = args[0] == "--record"
    roster, status = evaluate(args[1])
    status["roster"] = publish(path, roster, create)
    print("first exclusions", status["flow"]["first"])
    print("cohorts", status["sample"])
    print("intake receipt", publish(COUNT, pack(status), create))


if __name__ == "__main__":
    run(sys.argv[1:])
