"""Verify MGI G bibliographic rosters, logging only counts and inventory hashes."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

from acquire import BASE, FILES, LOG, ROOT, digest, issued, now
from historical_ids import audit_ids

INPUT = {
    "train.crosswalk.txt": (204728, "17b5e8bb86468e03faeaa8a0f3ce140308261ea19aea912f3570ada7d6ed9766"),
    "test.crosswalk.txt": (197166, "b04cb7184fc893a4d0d4f4b5837bcc2c45ed7bbabf1f75adbec21f8145c557ff"),
    "Gtrain.txt": (4158, "074e34110b7709f841d0a5f03b89ab0a9b5978bfe9bdef66501c4443c6cd1e4c"),
    "Gtest.txt": (4662, "cebeb8483d794a96e74bce138992d651ff47dfea176ba685f92eee63797445d8"),
}
DENOM = {
    "train": ("2002", 5837, 462, 5375, {"JBC":4199,"JCB":256,"PNAS":1382}),
    "test": ("2003", 6043, 518, 5525, {"JBC":4282,"JCB":359,"PNAS":1402}),
}
PRIOR = "ee9144c7904bbe6bbf289b2dfed754fde01e4139a13cab64cc299e3c3a4f8c5a"
CHECK = ROOT/"feasibility.json"


def require(ok, error):
    if not ok:
        raise ValueError(error)


def validate_receipts():
    seen, ok = Counter(), set()
    rows = issued()
    require(len(rows) % 2 == 0, "Partial request log")
    for req, event in zip(rows[::2], rows[1::2], strict=True):
        url = req["url"]
        name = url.removeprefix(BASE)
        seen[name] += 1
        require(name in INPUT and url == BASE+name and req["phase"] == "request"
                and req["attempt"] == seen[name] and req["method"] == "GET"
                and event["finished"] >= req["at"] and name not in ok
                and all(event[k]==req[k] for k in ("at","method","attempt","url")), "Request mismatch")
        if event["phase"]=="success":
            require(event["status"]==200 and (event["size"],event["sha256"])==INPUT[name],
                    "Receipt mismatch")
            ok.add(name)
        else:
            require(event["phase"]=="failure" and event.get("error"), "Undocumented failure")
    require(ok==set(FILES)==set(INPUT), "Incomplete request inventory")
    return dict(success=len(ok), failure=sum(seen.values())-len(ok), attempts=seen,
                ledger_sha256=digest(LOG.read_bytes()))


def read(name):
    path = ROOT/name
    require(path.is_file() and not path.is_symlink(), "Missing local roster")
    raw = path.read_bytes()
    require((len(raw),digest(raw))==INPUT[name], "Roster byte mismatch")
    return raw.decode("ascii").splitlines()


def canonical(pid):
    return re.fullmatch(r"[1-9][0-9]{7}", pid) is not None


def roster(split):
    year, n, yes, no, codes = DENOM[split]
    records, highwire = {}, set()
    for row in read(split+".crosswalk.txt"):
        fields = row.split("\t")
        require(len(fields)==4, "Expected four tab-separated columns")
        hw,pid,code,stamp = fields
        require(hw and not hw.isdecimal() and hw not in highwire and canonical(pid)
                and pid not in records and code in codes and stamp==year, "Crosswalk field mismatch")
        highwire.add(hw)
        records[pid] = code
    require(len(records)==n and Counter(records.values())==codes, "Journal denominators changed")
    selected = read("G"+split+".txt")
    require(all(map(canonical,selected)) and len(set(selected))==len(selected)==yes,
            "Invalid or repeated G identifier")
    positives = set(selected)
    require(positives <= records.keys() and len(records.keys()-positives)==no, "Unmapped G references")
    return set(records), positives, highwire


def summary(articles, positives):
    return dict(n=len(articles), positive=len(articles & positives), negative=len(articles - positives))


def assess():
    receipts = validate_receipts()
    rosters = {k:roster(k) for k in DENOM}
    shared = rosters["train"][0] & rosters["test"][0]
    require(not shared, "Duplicated PMIDs across years")
    ids, history = audit_ids()
    require(history["ids_sha256"]==PRIOR and len(ids)==1850983, "Changed historical corpus")
    result = {}
    for key,(all_ids,positives,_) in rosters.items():
        overlap = all_ids & ids
        kept = all_ids - ids
        result[key] = dict(year=DENOM[key][0], journals=DENOM[key][4], all=summary(all_ids,positives),
                           prior=summary(overlap,positives), retained=summary(kept,positives),
                           omitted_gold=len(positives-all_ids),
                           retained_sha256=digest(("\n".join(sorted(kept))+"\n").encode()))
    return dict(sources=INPUT, requests=receipts, history=history, cohorts=result,
                pmid_intersection=len(shared), exclusion="PMID only",
                code={p:digest((ROOT/p).read_bytes()) for p in
                      ("acquire.py","historical_ids.py","audit.py")})


def run():
    try:
        report = assess()
        raw = (json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
        if sys.argv[1:]==["--record"] and not CHECK.exists():
            with CHECK.open("xb") as file:
                file.write(raw)
        elif sys.argv[1:] not in ([],["--record"]):
            raise ValueError("Unknown option")
        require(CHECK.read_bytes()==raw,"Feasibility seal mismatch")
        print(json.dumps(dict(report["cohorts"], pmid_intersection=report["pmid_intersection"],
                              unique=report["history"]["unique"], seal=digest(raw)), sort_keys=True))
        note = dict(ok=True, report_sha256=digest(raw))
    except BaseException as exc:
        note = dict(ok=False, error=type(exc).__name__)
        raise
    finally:
        with (ROOT/"audit.jsonl").open("a",encoding="utf8", newline="\n") as out:
            out.write(json.dumps(dict(at=now(),**note),sort_keys=True)+"\n")


if __name__=="__main__":
    run()
