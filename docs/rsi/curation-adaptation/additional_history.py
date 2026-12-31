"""Historical identity scan for a separate feasibility study.

The 6,005 records from the first two intakes are always excluded. No word
selection, annotation or role assignment takes place in this file.
"""
from collections import Counter
import json
import sys

import additional_links as extra
import expanded_history as h
import index_inputs as i
import screen_index as original

EARLY = "b04f94d84cf0f488e8b7af337da810a9bd33b14f22a3ae0752e3609a595502ed"
PAIRED = "32db4477b9800dca4f265edd5f63a49ffdaf97f56c919593be11e8011c06499e"
LOCK = i.HERE / "additional.lock"
TABLE = i.HERE / "additional.json"
INPUTS = ("ADDITIONAL.md", "additional_links.py", "additional_history.py", "test_additional_history.py",
          "expanded.lock", "expanded.json", "pairing.lock", "capacity.json", "LIMITS.md")


def original_data():
    first = json.loads(i.read(i.HERE / "expanded.json", EARLY))
    second = json.loads(i.read(i.HERE / "capacity.json", PAIRED))
    i.need(not second["eligible"])
    records = json.loads(i.read(i.home() / "expanded_roster.json", first["roster"]))
    setup = json.loads(i.read(i.home() / "pairs.json", second["roster"]))
    i.need(len(records) == 5308 and len(setup["pairs"]) == 160)
    return records, setup


def plan(key):
    i.read(extra.folder() / "query.lock", key)
    history = json.loads(i.read(h.LOCK, json.loads(i.read(h.REPORT, EARLY))["plan"]))
    i.need(h.plan(history["check"]) == i.pack(history))
    return i.pack(dict(sources={s: i.sha(i.read(i.HERE / s)) for s in INPUTS},
                       procedure=key, order=h.ORDER, sizes=extra.COUNTS, aliases=6005))


def compare(rows, old, past):
    i.need(set(past) == set(original.ORDER[1:]))
    counts = Counter()
    for r in rows:
        i.need(r["group"] == extra.NAME and r["origin"] in extra.COUNTS)
        i.need(len(r["keys"]) == len(set(r["keys"])) and r["keys"])
        counts.update(r["keys"])
    repeat = {k for k, n in counts.items() if n >= 2}
    tiers = dict(duplicate=repeat, previous_intake=old, **past)
    output = []
    for row in rows:
        i.need(row["failure"] in ("", *h.PRIMARY))
        matches = [value for value in h.ORDER if value == row["failure"] or
                   (value in tiers and not tiers[value].isdisjoint(row["keys"]))]
        output.append(dict(row, reasons=matches, reason=matches[0] if matches else "retained"))
    return output


def run(args):
    local = i.home() / "additional_roster.json"
    if len(args) == 2 and args[0] == "--plan":
        i.need(not TABLE.exists() and not local.exists())
        data = plan(args[1])
        i.store(LOCK, data, True)
        print("history", i.sha(data))
        return
    i.need(len(args) == 2 and args[0] in ("--screen", "--verify"))
    create = args[0] == "--screen"
    if create:
        i.need(not TABLE.exists() and not local.exists())
    blob = i.read(LOCK, args[1])
    key = json.loads(blob)["procedure"]
    i.need(plan(key) == blob)
    stage, reader = original.setup()
    entries, _ = original_data()
    prior = i.index(reader.tags)
    i.need(len(prior) + len(entries) == 6005)
    existing = {k for x in (*entries, *prior) for k in x["keys"]}
    papers, metadata, receipts = extra.assemble(key)
    rows = h.collect(papers, metadata, reader)
    i.need(Counter(r["origin"] for r in rows) == extra.COUNTS)
    observed, details = h.history(rows, stage, reader)
    saved = compare(rows, existing, observed)
    stats = {k: h.flow([r for r in saved if r["origin"] == k])["pooled"] for k in extra.COUNTS}
    stats["pooled"] = h.flow(saved)["pooled"]
    roster = i.pack(saved)
    detail = i.pack(dict(plan=args[1], older=len(entries) + len(prior), inventory=details,
                         requests=receipts, rows=len(rows), counts=stats, roster=i.sha(roster)))
    i.store(local, roster, create)
    i.store(TABLE, detail, create)
    for name, part in stats.items():
        print(name, {k: n for k, n in part["first"].items() if n},
              "titles", part["journal_titles"], "multiple", part["multiple"])
    print(args[0], "summary", i.sha(detail), "roster", i.sha(roster))


if __name__ == "__main__":
    run(sys.argv[1:])
