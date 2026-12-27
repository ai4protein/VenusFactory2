"""Count exposure after actual terminal mistakes. No reserve reads or fitting."""
from hashlib import sha256
import json
from pathlib import Path

from agent.scientist.evidence_lab import matched_votes as m

ROOT = Path(__file__).resolve().parent
PREVIOUS = ROOT.parent/"venue-editor"
PATHS = range(1,13)
SEAL = "0e9ff4f18da7895f67ad2c32e12c35c397954f3974e30af9fa9eb975f580d401"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def load():
    def checked(name, expected):
        b = (PREVIOUS/name).read_bytes().replace(b"\r\n",b"\n")
        require(sha256(b).hexdigest()==expected, name)
        return json.loads(b)
    metadata = checked("sealed.json",SEAL)
    return checked("ledger.json",metadata["ledger.json"])["history"]


def event(history, path, g):
    source = history[f"{path}-real"]
    past = source[g-2]
    kind = past["action"]
    if kind=="failed" or not m.mistake(kind,past["differences"][4:]):
        return None
    parent = past["installed"]
    panel = dict(incumbent=parent,default=m.salience.DEFAULT)
    changed = {}
    for arm in ("real","repeat","hidden"):
        new = history[f"{path}-{arm}"][g-1]
        require(new["parent"]==parent,"unpaired incumbent")
        child = new["child"]
        panel[arm] = child or parent
        changed[arm] = bool(child) and any(child[z]!=parent[z] for z in ("trial","keep"))
    # A different decision on a colleague's real vector is hypothetical.
    pending,actual,terminal = [],{},{}
    for peer in PATHS:
        if path==peer:
            continue
        offer = history[f"{peer}-real"][g-1]
        if offer["action"]=="failed":
            continue
        key = offer["slot"]
        v = offer["differences"]
        pending.append(m.vote(key,panel,v[:2],v[2:4]))
        actual[key] = offer["action"]
        terminal[key] = v[4:]
        require(key not in {x["slot"] for x in source},"self evaluation")
    return dict(path=path,generation=g,kind=kind,changed=changed,
                peer_actions=actual,terminal=terminal,ballots=pending)


def count(sample):
    kind = sample["kind"]
    result = m.release(sample["ballots"],sample["terminal"])
    baseline = {k:v["incumbent"] for k,v in result.items()}
    same_error = {k for k,r in baseline.items() if r["wrong"] and r["action"]==kind}
    actual_error = {k for k,a in sample["peer_actions"].items()
                    if a==kind and m.mistake(a,sample["terminal"][k])}
    methods = {}
    for name in next(iter(result.values())):
        arm = {k:x[name] for k,x in result.items()}
        fixes = {k for k in same_error if not arm[k]["wrong"]}
        switches = {k for k in same_error if arm[k]["action"]!=kind}
        methods[name] = dict(
            switches=sorted(switches), fixes=sorted(fixes),
            introduced=sum(not baseline[k]["wrong"] and arm[k]["wrong"] for k in arm),
            corrected=sum(baseline[k]["wrong"] and not arm[k]["wrong"] for k in arm),
            errors=sum(v["wrong"] for v in arm.values()),
            earned=sum(v["value"] for v in arm.values()),
            saved=sum(v["value"]-baseline[k]["value"] for k,v in arm.items()))
    return dict(path=sample["path"], generation=sample["generation"], after=kind,
                valid_targets=sorted(result), matched=sorted(same_error),
                supplier_mistakes=sorted(actual_error), changed=sample["changed"], methods=methods)


def summarize(rows):
    judges = ("real","repeat","hidden","default","incumbent")
    paths = {r["path"] for r in rows}
    opportunities = [r for r in rows if r["changed"]["real"] and r["matched"]]
    slots = 11*len(rows)
    attempts = sum(len(r["valid_targets"]) for r in rows)
    def merged(attr):
        return len({key for r in rows for key in r[attr]})
    def mean(units):
        return units/(400000*slots) if slots else None
    metrics = {}
    for a in judges:
        values = [r["methods"][a] for r in rows]
        info = {k:sum(v[k] for v in values) for k in ("corrected","introduced","errors")}
        info.update(return_bp=mean(sum(v["earned"] for v in values)),
                    over_incumbent_bp=mean(sum(v["saved"] for v in values)),
                    switches=sum(len(v["switches"]) for v in values),
                    fixes=sum(len(v["fixes"]) for v in values),
                    paths_with_fix=len({r["path"] for r in rows if r["methods"][a]["fixes"]}))
        metrics[a]=info
    n = len({r["path"] for r in opportunities})
    compare = (mean(sum(r["methods"]["real"]["earned"] + r["methods"]["repeat"]["earned"]
                        - 2*r["methods"]["hidden"]["earned"] for r in rows))/2 if slots else None)
    return dict(histories=len(rows),paths=len(paths),slots=slots,valid=attempts,
                unique_targets=merged("valid_targets"), unique_matched=merged("matched"),
                same_error=sum(len(r["matched"]) for r in rows),
                supplier_mistakes=merged("supplier_mistakes"),
                changed=sum(r["changed"]["real"] for r in rows),
                histories_with_opportunity=len(opportunities),eligible_paths=n,adequate=n>=6,
                methods=metrics,full_minus_hidden_bp=compare)


def replay():
    history = load()
    samples = [sample for g in (3,4,5) for path in PATHS if (sample:=event(history,path,g))]
    rows = [count(sample) for sample in samples]
    strata = {act:summarize([r for r in rows if r["after"]==act]) for act in "RWA"}
    return dict(development_only=True,prior_seal=SEAL,exposures=rows,by_error=strata,
                pooled=summarize(rows),adequate=all(v["adequate"] for v in strata.values()))


if __name__=="__main__":
    print(json.dumps(replay(),sort_keys=True,allow_nan=False,indent=2))
