"""Describe changes in submitted programs without opening questions, choices or scores."""
from collections import Counter
from hashlib import sha256
import json
from math import gcd
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
CODE = ROOT.parents[2]
MODULE = CODE / "src/agent/scientist/evidence_lab/audit_policy.py"
PIN = "dc0f9c2dcde1aacf4171de9d0d3cdabe9895618b0af43d000e6fa6050f4a2561"
ARMS = ("matched", "rotated", "withheld")
PARTS = dict(rank=("rank",), probe=("probe",), action=("install", "restore"),
             update=("update",), select=("select",))


def require(ok):
    if not ok:
        raise ValueError("revision record")


def packed(item):
    return (json.dumps(item, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def checked(path, key):
    require(path.resolve() == path and path.is_file())
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == key)
    return raw


checked(MODULE, PIN)
sys.path.insert(0, str(MODULE.parent))
import audit_policy as policy  # noqa: E402

require(Path(policy.__file__).resolve() == MODULE)


def component(rule, part):
    """Keep relative scale across the two change scores and absolute scale in credit."""
    raw = {}
    for field in PARTS[part]:
        for coefficient, term in getattr(rule, field).terms:
            if coefficient:
                raw[field, term] = coefficient
    core = {key: v for key, v in raw.items() if key[1] or part in ("action", "update")}
    factor = 1 if part == "update" else gcd(*core.values()) or 1
    return raw, {key: v//factor for key, v in core.items()}


def describe(history, offer, part):
    old = [component(rule, part) for rule in history]
    last, previous = old[-1]
    raw, current = component(offer, part)
    seen = {term for _, frame in old for term in frame}
    added = set(current)-seen
    previous_letters = {(k, letter) for k, word in seen for letter in word}
    letters = {(k, letter) for k, word in added for letter in word}
    if raw == last:
        label = "unchanged"
    elif current == previous:
        label = "same_order"
    elif set(current) == set(previous):
        label = "reweighted"
    elif added:
        label = "new_term"
    else:
        label = "rearranged"
    return dict(kind=label, returns=current != previous and any(current == v for _, v in old[:-1]),
                terms=len(current), new_terms=len(added), new_inputs=len(letters-previous_letters),
                squares=sum(len(t) == 2 and t[0] == t[1] for _, t in added),
                interactions=sum(len(t) == 2 and t[0] != t[1] for _, t in added))


def summarize(rows, series):
    require(len(rows) == 156 and len(series) == 36)
    records = {r["case"]: r for r in rows}
    require(len(records) == 156)
    paths = {(unit["block"], unit["arm"]): unit["offers"] for unit in series}
    require(len(paths) == 36)
    results = {}
    for block in range(12):
        for arm in ARMS:
            require((block, arm) in paths and len(paths[block, arm]) == 5)
            previous = [policy.INITIAL]
            for g, obj in enumerate(paths[block, arm], 1):
                source = "shared" if g == 1 else arm
                key = f"audit22-{block:02d}-{source}-{g}"
                require(key in records)
                r = records[key]
                require(r["rule"] == obj and r["status"] in ("valid", "invalid_expression", "failed_delivery"))
                require((r["status"] == "valid") == (obj is not None))
                item = dict(case=key, history=source, generation=g, status=r["status"], parts={})
                if obj is not None:
                    rule = policy.Rule.parse(obj)
                    require(rule.export() == obj)
                    item["parts"] = {k: describe(previous, rule, k) for k in PARTS}
                    previous.append(rule)
                require(key not in results or g == 1 and results[key] == item)
                results[key] = item
    require(set(results) == set(records))
    values = list(results.values())
    totals = {}
    for name in ("shared", *ARMS):
        part = [v for v in values if v["history"] == name]
        require(len(part) == (12 if name == "shared" else 48))
        valid = [v["parts"] for v in part if v["parts"]]
        counts = {}
        for k in PARTS:
            fields = [v[k] for v in valid]
            counts[k] = dict(kinds=dict(Counter(f["kind"] for f in fields)),
                             returns=sum(f["returns"] for f in fields),
                             new_input=sum(f["new_inputs"] > 0 for f in fields),
                             new_interaction=sum(f["interactions"] > 0 for f in fields),
                             new_square=sum(f["squares"] > 0 for f in fields))
        totals[name] = dict(attempts=len(part), valid=len(valid), counts=counts)
    return dict(totals=totals, submissions=sorted(values, key=lambda x: x["case"]))


def derive(key):
    archive = json.loads(checked(ROOT/"writer_archive.lock", key))
    checked(ROOT/"writing.lock", archive["contract"])

    def public(name):
        path = ROOT/name
        return checked(path, archive["public"][path.relative_to(CODE).as_posix()])

    rows = [json.loads(r) for r in public("responses.jsonl").splitlines()]
    table = summarize(rows, json.loads(public("drafts.json"))["series"])
    return packed(dict(archive=key, code=sha256(Path(__file__).read_bytes()).hexdigest(),
                       policy=PIN, **table))


def main(args):
    require(len(args) == 2 and args[0] in ("--write", "--check"))
    raw = derive(args[1])
    target = ROOT/"program_forms.json"
    require(target.resolve() == target)
    if args[0] == "--write":
        with target.open("xb") as handle:
            handle.write(raw)
    require(target.read_bytes() == raw and derive(args[1]) == raw)
    print("submission forms", sha256(raw).hexdigest(), "cases", len(json.loads(raw)["submissions"]))


if __name__ == "__main__":
    main(sys.argv[1:])
