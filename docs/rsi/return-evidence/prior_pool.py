"""Carry article, journal and personal-name exclusions forward. No assessment input."""
import re
import sys

from archive_client import HERE, document, home, need, pack, put, read, sha

EARLIER = HERE.parent / "common-edit"
sys.path.insert(0, str(EARLIER))
import sample_articles as previous
import check_allocation as other

SAMPLE = "ce3a21a17bc918d1afb81e9bc96325aa840388f976ecbac17411bec97b5b65e8"
AUDIT = "cd62578f18c4c54926855ac536f2daee9da5be6cb5a05ab6d41c917276cbab73"
TABLE = HERE / "earlier.json"
LOCK = HERE / "earlier.lock"


def plan():
    manifest = document(previous.TABLE, SAMPLE)
    need(previous.HERE == EARLIER)
    spec = document(previous.LOCK, manifest["plan"])
    need(read(previous.LOCK) == previous.specification(spec["complete"]))
    audit = document(EARLIER / "allocation.lock", AUDIT)
    need(audit["sample"] == SAMPLE and audit["pairs"] == 495 and not audit["unmatched"])
    for filename, code in audit["code"].items():
        read(EARLIER / filename, code)
    return pack(dict(sample=SAMPLE, allocation=AUDIT, first=previous.EARLIER,
                     source=sha(read(EARLIER / "literature_http.py")),
                     code={name: sha(read(HERE / name)) for name in
                           ("QUESTION.md", "HISTORY.md", "prior_pool.py", "test_prior_pool.py")}))


def extend(initial, rows, pairs):
    need(set(initial) == {"identities", "expanded", "additional", "web", "people", "venues"})
    need(all(items and items == sorted(set(items)) for items in initial.values()))
    found = {r["key"]: r for r in rows}
    need(len(found) == len(rows))
    assigned = [r[k] for r in pairs for k in ("support", "target")]
    need(assigned and len(assigned) == len(set(assigned)))
    need(all(found[k]["reason"] == "eligible" and found[k]["people"] and found[k]["venues"] for k in assigned))
    identities = sorted({v for row in rows for v in row["keys"]})
    people = set(initial["people"])
    for code in assigned:
        people.update(found[code]["people"])
    # Keep all alias edges, including edges on unassigned and ineligible records.
    names = set(initial["venues"])
    for code in assigned:
        names.update(found[code]["venues"])
    components, restricted = previous.groups.components(rows, names)
    direct = len(names)
    for r in rows:
        if r["venues"] and components[r["key"]] in restricted:
            names.update(r["venues"])
    need(all(components[k] in restricted for k in assigned))
    result = dict(initial, common_edit=identities, venues=sorted(names), people=sorted(people))
    stats = dict(articles=len(rows), assignments=len(assigned),
                 assigned_groups=len({components[k] for k in assigned}),
                 expanded_venue_keys=len(names) - direct, old_venue_keys=len(initial["venues"]),
                 old_author_keys=len(initial["people"]), sets={k: len(v) for k, v in result.items()})
    return result, stats


def create(pin):
    need(read(LOCK, pin) == plan())
    status = document(previous.TABLE, SAMPLE)
    prior = previous.old()
    panel = document(previous.home() / "allocation.json", status["private"])
    rows = panel["records"]
    need(len(rows) == 8000 and len({r["number"] for r in rows}) == 8000)
    roster, counts = previous.groups.allocate(rows, prior)
    need(pack(roster) == pack(panel["roster"]) and pack(counts) == pack(status["sample"]))
    report = other.validate(panel, prior, counts)
    audit = document(EARLIER / "allocation.lock", AUDIT)
    need(all(report[k] == audit[k] for k in report))
    result, stats = extend(prior, rows, roster)
    need(stats["assignments"] == 990 and stats["assigned_groups"] == 296)
    need(all(re.fullmatch(r"[tsjmdpral]?[a-f0-9]{64}", v) for block in result.values() for v in block))
    raw = pack(result)
    return raw, dict(plan=pin, **stats, prior_assignments=602, private=sha(raw))


def old(key):
    ref = document(TABLE, key)
    need(read(LOCK, ref["plan"]) == plan())
    pool = document(home() / "prior_keys.json", ref["private"])
    need(ref["sets"] == {k: len(v) for k, v in pool.items()})
    return pool


def run(args):
    private = home() / "prior_keys.json"
    if args == ["--plan"]:
        need(not TABLE.exists() and not private.exists())
        print("history", put(LOCK, plan()))
        return
    need(len(args) == 2 and args[0] in ("--record", "--check"))
    new = args[0] == "--record"
    if new:
        need(not TABLE.exists() and not private.exists())
    payload, status = create(args[1])
    put(private, payload, new)
    print("sets", status["sets"], "added venue aliases", status["expanded_venue_keys"])
    print("history report", put(TABLE, pack(status), new))


if __name__ == "__main__":
    run(sys.argv[1:])
