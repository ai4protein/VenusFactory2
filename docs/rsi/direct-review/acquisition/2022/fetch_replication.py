"""Reproduce the 2023 bibliographic sampling design on 2022 reviews. No scoring."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys
from threading import Event

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent / "direct-review-validation"
PINS = {
    "fetch_direct.py": "1e1f7ba4956c6c8dad880d9acdfbe4e2d60c1fcd73203ee7544303a4cff39736",
    "rules.json": "345e3ba8f73b8ade9546dc0e819f4ba77c536130a730ba74eb158721c9dfecb8",
    "cohort.json": "ef84915581ec378e466de126ebb250f1baefa40f619551770b463daa08e30639",
    "inventory.json": "bd4e114d2a0209c8db857c2030ea8d94be4c9bdf03f4690a69b14b38c97334d8",
    "retrieval.jsonl": "528f7bd8c673adcf60cde823e2e75bc94d2c7b76ce787259bdc60c92eec718d1",
}
SALT = "vf-direct-replication|"


def require(condition):
    if not condition:
        raise ValueError("Inventory verification failed")


def filehash(path):
    require(path.is_file() and not path.is_symlink())
    return sha256(path.read_bytes()).hexdigest()


def load_previous():
    require(OLD.resolve() != ROOT.resolve())
    require(filehash(OLD/"fetch_direct.py") == PINS["fetch_direct.py"])
    spec = spec_from_file_location("prior_direct_review", OLD/"fetch_direct.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


old = load_previous()
fetch, replica, text, digest = old.fetch, old.replica, old.text, old.digest
QUERY = old.QUERY.replace("2023-", "2022-")


def note(action, **fields):
    line = json.dumps(dict(at=old.now(), action=action, **fields), sort_keys=True)
    with (ROOT/"events.jsonl").open("a", encoding="utf8", newline="\n") as f:
        f.write(line+"\n")
    print(line, flush=True)


def check_receipts(folder, rules, count):
    records = [json.loads(line) for line in (folder/"retrieval.jsonl").read_bytes().splitlines()]
    success = Counter((r["request"], r["body"], r["returned"]) for r in records if "error" not in r)
    for path in [*folder.glob("search-*.json"), *(folder/"refs").glob("*.json")]:
        page = fetch.read(path)
        expected = rules["source_fields" if path.parent == folder else "reference_fields"]
        require(set(page) == {"url","body","items","cursor","hits"})
        require(all(set(item) == set(expected) for item in page["items"]))
        success[page["url"], page["body"], len(page["items"])] -= 1
    require(all(n == 0 for n in success.values()))
    require(len(list((folder/"refs").glob("*-1.json"))) == count)
    events = [json.loads(s) for s in (folder/"events.jsonl").read_bytes().splitlines()]
    require(events[0]["action"] == "locked" and events[0]["at"] < min(r["at"] for r in records))
    return dict(requests=len(records), failures=sum("error" in x for x in records))


def inventory(docs, plan, references, ids, names, history, seal):
    meta, _, queries, titles, _ = replica._prepare(docs, plan["selected"], references, ids, names)
    for key in ("prior_source_sha256", "prior_cohort_sha256"):
        meta["legacy_2025_"+key] = meta.pop(key)
    meta.update(source_sha256=digest([docs,references]), cohort_sha256=digest(plan),
                rules_sha256=seal, history=history)
    return meta, {int(p) for p in (*queries, *titles)}, set(queries.values()) | set(titles.values())


def historical():
    require(all(filehash(OLD/name) == checksum for name,checksum in PINS.items()))
    ids, names, history = old.history()
    seal = old.lock(history, create=False)
    require(seal == PINS["rules.json"])
    cache = old.Inventory(online=False)
    plan, docs = old.select(cache.reviews(), ids, names)
    require(len(plan["selected"]) == 600 and plan == fetch.read(OLD/"cohort.json"))
    refs = {pid:cache.references(pid) for pid in plan["selected"]}
    check_receipts(OLD, old.rules(history), 600)
    meta, used_ids, used_names = inventory(docs, plan, refs, ids, names, history, seal)
    require(fetch.read(OLD/"inventory.json") == meta)
    require(digest(meta) == "a482acc03b50f9bd856ede27d1754b71bae69b3134b4b9bb76e69ff3b83f971d")
    # Update from every result and every raw source edge, before any filtering.
    raw_ids, raw_names = replica._blocked(set(), docs, refs)
    require(used_ids <= raw_ids and used_names <= raw_names)
    ids.update(raw_ids)
    names.update(raw_names)
    info = dict(prior=history, direct_sha256=PINS, direct_search=len(docs),
                direct_review_count=len(refs), direct_references=sum(map(len,refs.values())),
                direct_ids=len(raw_ids), direct_titles=len(raw_names),
                ids=len(ids), titles=len(names), ids_sha256=digest(sorted(map(str,ids))),
                titles_sha256=digest(sorted(names)))
    return ids, names, info, (raw_ids,raw_names,used_ids,used_names)


def rules(history):
    plan = old.rules(history)
    plan["query"], plan["order_prefix"] = QUERY, SALT
    plan["review_filters"] = [x.replace("2023-", "2022-") for x in plan["review_filters"]]
    plan["history_sources"].append("All 2023 search results and 600 unfiltered bibliographies")
    plan["scripts_sha256"][Path(__file__).name] = filehash(Path(__file__))
    return plan


def lock(plan, create):
    path, seal = ROOT/"rules.json", ROOT/"rules.sha256"
    if create:
        require(not any((ROOT/n).exists() for n in ("rules.json","rules.sha256","retrieval.jsonl",
                                                    "cohort.json","inventory.json","refs")))
        require(not any(ROOT.glob("search-*.json")))
    old.verify(path, plan, create)
    signature = filehash(path)
    if create:
        with seal.open("x", encoding="ascii", newline="\n") as out:
            out.write(signature+"\n")
    require(seal.read_text(encoding="ascii").strip() == signature)
    return signature


def select(pages, ids, names):
    docs = [r for page in pages for r in page["items"]]
    require(all(page["hits"] == len(docs) for page in pages))
    require(len({r["id"] for r in docs}) == len(docs))
    eligible = {}
    for row in docs:
        p, title = row["id"], text._normal(row["title"])
        if (row["source"] == "MED" and p.isascii() and p.isdecimal() and not p.startswith("0")
                and int(p) not in ids and title not in names and row["hasReferences"] == "Y"
                and row["isOpenAccess"] == "Y" and row["firstPublicationDate"].startswith("2022-")
                and {"protein","proteins"}.intersection(title.split())):
            eligible[p] = title
    unique = {}
    for pid in sorted(eligible, key=lambda p:fetch.sha(SALT+p)):
        unique.setdefault(eligible[pid],pid)
    cohort = dict(hits=len(docs), eligible=len(eligible), unique=len(unique), query=QUERY,
                  selected=list(unique.values())[:600])
    return cohort, docs


class Inventory(fetch.Bibliography):
    restricted = old.Inventory.restricted

    def __init__(self, online):
        super().__init__(ROOT, online=online)
        self.halted = Event()

    def log(self, event):
        super().log(event)
        if event.get("status") in (401,403,404):
            self.halted.set()
            raise PermissionError("Archive unavailable")

    def page(self, endpoint, params, path):
        if self.halted.is_set():
            raise RuntimeError("Acquisition halted")
        if endpoint == "search":
            params = dict(params, query=QUERY)
        try:
            return super().page(endpoint, params, path)
        except Exception:
            self.halted.set()
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--lock", action="store_true")
    mode.add_argument("--fetch", action="store_true")
    mode.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    ids, names, info, previous = historical()
    plan = rules(info)
    seal = lock(plan, args.lock)
    if args.lock:
        note("locked", rules_sha256=seal, ids=len(ids), titles=len(names),
             direct_ids=info["direct_ids"], direct_titles=info["direct_titles"])
        return
    note("start", online=args.fetch, rules_sha256=seal)
    cache = Inventory(online=args.fetch)
    cohort, docs = select(cache.reviews(), ids, names)
    chosen = cohort["selected"]
    note("selection", hits=len(docs), eligible=cohort["eligible"], unique=cohort["unique"],
         selected=len(chosen), cutoff=600)
    require(len(chosen) == 600)
    old.verify(ROOT/"cohort.json", cohort, args.fetch)
    if args.fetch:
        (ROOT/"refs").mkdir(exist_ok=True)
    refs = {}
    with ThreadPoolExecutor(max_workers=plan["workers"]) as pool:
        for pid, entries in zip(chosen, pool.map(cache.restricted,chosen), strict=True):
            refs[pid] = entries
            if len(refs) % 50 == 0:
                note("bibliographies", count=len(refs))
    requests = check_receipts(ROOT, plan, 600)
    meta, final_ids, final_names = inventory(docs, cohort, refs, ids, names, info, seal)
    raw_ids, raw_names, used_ids, used_names = previous
    check = dict(overlap_full2023_id=len(final_ids & raw_ids),
                 overlap_full2023_title=len(final_names & raw_names),
                 overlap_used2023_id=len(final_ids & used_ids),
                 overlap_used2023_title=len(final_names & used_names),
                 overlap_history_id=len(final_ids & ids), overlap_history_title=len(final_names & names))
    require(not any(check.values()))
    require(len(final_ids) == len(final_names) == meta["reviews"]+meta["candidates"])
    require(all(filehash(OLD/name) == checksum for name,checksum in PINS.items()))
    old.verify(ROOT/"inventory.json", meta, args.fetch)
    old.verify(ROOT/"overlap.json", check, args.fetch)
    note("inventory", **requests, **check, groups=meta["topics"], queries=meta["reviews"],
         candidates=meta["candidates"], references=meta["references"],
         below_minimum=meta["below_minimum"], remainder=meta["remainder"],
         inventory_sha256=digest(meta))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        tb = exc.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        note("halt", error=type(exc).__name__, status=getattr(exc,"code",None),
             location=Path(tb.tb_frame.f_code.co_filename).name, line=tb.tb_lineno)
        raise SystemExit(1)
