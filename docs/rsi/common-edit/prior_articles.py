"""Match the older inventories using the archived aliases. No outcome or score is consulted."""
import json
import os
from pathlib import Path
import re
import sys

from literature_http import HERE, document, home, need, pack, put, read, sha

PREVIOUS = HERE.parent / "curation-adaptation"
sys.path.insert(0, str(PREVIOUS))
import article_links
import expanded_history as historical
import index_inputs
import pairing
import screen_index
import word_shape

FIRST = "5c8abf8d31c22a22cd4accae88f2616691db4f572f9cf19665207cd4ea7fc7d7"
EXPANDED = "b04f94d84cf0f488e8b7af337da810a9bd33b14f22a3ae0752e3609a595502ed"
ADDED = "ba8a2a18bb314dece7d5e19e0e2c4a1d405fa6695b0e45737334de17808a1f16"
CATALOGUE = "17e3c81defc11a1cd2226aca79a13d56dab5d199aaf755104a6e6833df7dd4ff"
PUBLICATIONS = "298fbae400cacd158e2fd60e3394655c0323d85f2ee9e0356a57390bea94b918"
REFERENCE = "e32cbe4d7ea0d6f18d144ae19b937d0df79454619a8d06e908a8f73894a3fff1"
INDEX = HERE / "exclusions.lock"
PUBLIC = HERE / "exclusions.json"


def retained():
    files = (("identities", FIRST, "eligibility", 697), ("expanded", EXPANDED, "expanded_roster", 5308),
             ("additional", ADDED, "additional_roster", 4250))
    old = {}
    for meta, pin, name, n in files:
        status = document(PREVIOUS / (meta + ".json"), pin)
        rows = document(index_inputs.home() / (name + ".json"), status["roster"])
        need(len(rows) == n and all(r["keys"] for r in rows))
        old[meta] = sorted({k for row in rows for k in row["keys"]})
    episodes, people = word_shape.roster()
    need(len(people) == 602 and len(episodes["pairs"]) == 301)
    sources = {e["venue"] for e in episodes["pairs"]}
    need(len(sources) == 161)
    old["people"] = sorted({z for row in people.values() for z in row["people"]})
    old["venues"] = sorted({z for row in people.values() for z in row["venues"]})
    return old


def catalogue(reader):
    area = Path(os.environ["VF2_CATALOGUE_ARCHIVE"])
    ref = Path(os.environ["VF2_REFERENCE_PROFILES"])
    need(all(p.is_absolute() and p.resolve() == p for p in (area, ref)))
    files = sorted((area / "publications").glob("batch_*.json"))
    need(len(files) == 193)
    raw = [read(p) for p in files]
    need(sha(b"".join(bytes.fromhex(sha(x)) for x in raw)) == CATALOGUE)
    lookups = {item["key"]: item for item in map(json.loads, raw)}
    need(len(lookups) == len(files))
    names = {v for record in lookups.values() for v in record["ids"]}
    need(len(names) == 5460)
    panels = json.loads(read(ref, REFERENCE))["profiles"]
    need(len(panels) == 871)
    chosen = {str(row["relatedPmid"]) for row in panels}
    need(all(re.fullmatch(r"[1-9][0-9]{0,10}", k) for k in names | chosen))
    tags = reader.tags("", [], names | chosen)
    found = set()
    receipts = []
    for key, expected in sorted(lookups.items()):
        need(re.fullmatch(r"lit[a-f0-9]{24}", key))
        payload = read(area / "cache" / (key + ".bin"))
        receipts.append(bytes.fromhex(sha(payload)))
        rows = json.loads(payload)["resultList"]["result"]
        need({x["pmid"] for x in rows} == {x["pmid"] for x in expected["articles"]})
        for item in rows:
            code = item["pmid"]
            need(code in expected["ids"] and item["id"] == code and item["source"] == "MED")
            found.add(code)
            tags.update(reader.tags(item.get("title") or "", [item.get("doi") or ""], [code],
                                    [item.get("pmcid") or ""]))
    need(sha(b"".join(receipts)) == PUBLICATIONS and len(found) == 5458)
    summary = dict(requests=len(receipts), queries=len(names), returned=len(found), deployed=len(chosen),
                   total_numbers=len(names | chosen), aliases=len(tags))
    return sorted(tags), summary


def plan():
    prior = ("article_links.py", "expanded_history.py", "index_inputs.py", "pairing.py", "screen_index.py",
             "word_shape.py", "additional_history.py", "supplement_pool.py", "expanded_inputs.py")
    current = ("ELIGIBILITY.md", "prior_articles.py", "test_prior_articles.py", "literature_http.py")
    return pack(dict(sources=[FIRST, EXPANDED, ADDED, CATALOGUE, PUBLICATIONS, REFERENCE],
                     previous={name: sha(read(PREVIOUS / name)) for name in prior},
                     code={name: sha(read(HERE / name)) for name in current}, history=screen_index.PINS))


def combine(old, extra):
    need(set(old) == {"people", "venues", "identities", "expanded", "additional"})
    need(all(row == sorted(set(row)) and row for row in [*old.values(), extra]))
    need(all(re.fullmatch(r"[tsjdpral]?[a-f0-9]{64}", k) for group in [*old.values(), extra] for k in group))
    return dict(old, web=extra)


def run(args):
    need(args and args[0] in ("--plan", "--record", "--check"))
    private = home() / "prior_keys.json"
    if args[0] == "--plan":
        need(len(args) == 1 and not PUBLIC.exists() and not private.exists())
        print("history", put(INDEX, plan()))
        return
    need(len(args) == 2 and read(INDEX, args[1]) == plan())
    create = args[0] == "--record"
    if create:
        need(not PUBLIC.exists() and not private.exists())
    _, reader = screen_index.setup()
    old = retained()
    extra, summary = catalogue(reader)
    all_keys = combine(old, extra)
    data = pack(all_keys)
    status = dict(plan=args[1], panels=[697, 5308, 4250], earlier_assigned=602, earlier_journals=161,
                  catalogue=summary, groups={k: len(v) for k, v in all_keys.items()}, private=sha(data))
    put(private, data, create)
    print("approved exclusions", summary, "public", put(PUBLIC, pack(status), create))


if __name__ == "__main__":
    run(sys.argv[1:])
