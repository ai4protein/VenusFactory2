"""Recover the paired sample while retaining the full exclusion flow."""
import sys

import abstract_metadata as m
import journal_groups as groups
import prior_articles as prior
import read_archive as source
from literature_http import HERE, document, home, need, pack, put, read, sha

BATCH = "b2a013973a96382894fdf04bb08a2c8b20deefb83b068e2f45adf6084ddfa528"
EARLIER = "b65806d88a6aae850142b9726a18923dcb659489ef775db7ff82fb3884cd1893"
LOCK = HERE / "sampling.lock"
TABLE = HERE / "sampling.json"
METHODS = ("abstract_metadata.py", "journal_groups.py", "test_article_frame.py",
           "sample_articles.py", "test_sampling.py", "ELIGIBILITY.md", "INTERPRETATION.md")


def specification(key):
    need(read(source.LOCK, BATCH) == source.spec())
    need(document(source.STATUS, key)["lock"] == BATCH)
    manifest = document(prior.PUBLIC, EARLIER)
    need(read(prior.INDEX, manifest["plan"]) == prior.plan())
    return pack(dict(previous=EARLIER, complete=key, schedule=BATCH, sources={f: sha(read(HERE / f))
                     for f in METHODS}, removal_order=m.STEPS))


def verified_articles(key):
    """Yield only from complete replies, including all failed attempts in the final check."""
    status = document(source.STATUS, key)
    need(status["lock"] == BATCH and status["success"] == 157)
    sample = source.base.chosen()
    jobs, initial, trace = source.original()
    count = 0
    bundles = []
    for name, packet, articles in source.records(jobs, initial, trace, False):
        bundles.append([name, sha(pack(packet)), sha(pack(list(articles)))])
        for entry in packet:
            year, requested = sample[count]
            need(requested == entry)
            count += 1
            yield entry, year, articles[entry]
    need(count == 8000 and bundles == status["tables"] and trace == status["attempts"])
    need(status["requests"] == len(trace))


def old():
    src = document(prior.PUBLIC, EARLIER)
    old = document(home() / "prior_keys.json", src["private"])
    need({k: len(v) for k, v in old.items()} == src["groups"])
    return old


def totals(rows):
    all_rows = m.summary(rows)
    years = {str(y): m.summary([r for r in rows if r["year"] == y]) for y in range(2016, 2026)}
    need(all(entry["input"] == 800 for entry in years.values()))
    need(all_rows["input"] == 8000)
    for group in ("first", "any_match"):
        for name, n in all_rows[group].items():
            need(sum(row[group][name] for row in years.values()) == n)
    return dict(total=all_rows, years=years)


def assemble(records, earlier, aliases):
    checked = m.exclude(records, earlier, aliases)
    flow = totals(checked)
    roster, sample = groups.allocate(checked, earlier)
    need(sample["pairing"]["eligible"] == flow["total"]["first"]["eligible"])
    need(len(roster) == sum(row["pairs"] for row in sample["roles"].values()))
    need(all(item["role"] in groups.ROLES for item in roster))
    return dict(records=checked, roster=roster), dict(flow=flow, sample=sample)


def assess(key):
    specification_key = document(LOCK, key)["complete"]
    need(read(LOCK, key) == specification(specification_key))
    prior_data = old()
    history, reader = prior.screen_index.setup()
    rows = [m.describe(entry, number, year, reader)
            for number, year, entry in verified_articles(specification_key)]
    need(len(rows) == 8000)
    print("checked publication identities", len(rows), flush=True)
    aliases, history_summary = prior.historical.history(rows, history, reader)
    print("matched against earlier catalogues", flush=True)
    private, summary = assemble(rows, prior_data, aliases)
    payload = pack(private)
    return payload, dict(plan=key, history=history_summary, private=sha(payload), **summary)


def run(args):
    need(len(args) == 2 and args[0] in ("--plan", "--record", "--check"))
    name = home() / "allocation.json"
    if args[0] == "--plan":
        need(not TABLE.exists() and not name.exists())
        print("sample lock", put(LOCK, specification(args[1])))
        return
    create = args[0] == "--record"
    if create:
        need(not TABLE.exists() and not name.exists())
    payload, status = assess(args[1])
    put(name, payload, create)
    print("assessment", status["sample"], flush=True)
    print("first exclusions", status["flow"]["total"]["first"])
    print("sampling", put(TABLE, pack(status), create))


if __name__ == "__main__":
    run(sys.argv[1:])
