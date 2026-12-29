"""Freeze all decisions before releasing any outcomes. Replays use only public files."""
import json
import sys

from frame import HERE, ARCHIVE, counts, need, digest, pack, save
from projection import SEAL, FLOW, sensitivity
from acquire import log, validate
from bench import plan
from measure import score, UNIT
from project import load

ROOT = HERE.parents[2]
INPUTS = HERE / "evaluation.json"
RULES = HERE / "choices.json"
RESULT = HERE / "results.json"
PRIOR = "5e41ea7cce6fda91339919e0681b736871ef741750eb342b627d03a1f8575d43"


def inputs(path):
    raw = path.read_bytes()
    info = json.loads(FLOW.read_bytes())
    need(not path.is_symlink() and digest(raw) == info["seal"])
    batches = json.loads(raw)
    need(len(batches) == len(info["periods"]) == 2)
    for batch, facts in zip(batches, info["periods"], strict=True):
        need(digest(pack(batch)) == facts["signature"])
        n = len(batch["rows"])
        need(n == facts["test"] and n >= 2)
        need(all(len(batch[k]) == n for k in ("seen", "strict", "order")))
        need(all(type(v) is bool for v in batch["seen"] + batch["strict"]))
        need(sum(batch["seen"]) == facts["seen"] and n-sum(batch["strict"]) == facts["tied"])
        pilot = sensitivity(n)
        need(set(facts["detectable"]) == set(pilot))
        need(all(abs(pilot[k]-z) < 1e-9 for k, z in facts["detectable"].items()))
        for order, journal in zip(batch["order"], batch["rows"], strict=True):
            need(all(type(i) is int for i in order) and sorted(order) == list(range(9)))
            need(len(journal) == 2)
            for p, y in journal:
                need(len(p) == len(y) == 20)
                need(all(type(q) is int and 0 <= q <= 1000000 for q in p))
                need(all(type(z) is int and z in (0, 1) for z in y))
    return batches


def signature():
    prior = (ARCHIVE / "release.lock").read_bytes()
    need(digest(prior) == PRIOR)
    for name, value in json.loads(prior).items():
        need(digest((ROOT/name).read_bytes()) == value)
    files = [HERE/p for p in ("inventory.jsonl", "ranges.jsonl", "assignment.json",
                              "pilot.json", "overlap.json", "bundle.txt")]
    files.extend(p for p in HERE.iterdir() if p.suffix in (".py", ".md") and p.name != "README.md")
    files.extend(ROOT/name for name in (HERE/"bundle.txt").read_text("ascii").splitlines()
                 if (ROOT/name).is_file())
    return digest(pack({p.relative_to(ROOT).as_posix(): digest(p.read_bytes()) for p in files}))


def freeze(path, value, create):
    if create and not path.exists():
        save(path, value)
    need(not path.is_symlink() and path.read_bytes() == pack(value))


def subsets(details, batch):
    """Unadjusted changes within previously seen, unseen and strict-date journals."""
    a = details["fixed"]["losses"]["matched"]
    out = {}
    for name, valid in (("seen", batch["seen"]), ("unseen", [not x for x in batch["seen"]]),
                        ("strict", batch["strict"]), ("tied", [not x for x in batch["strict"]])):
        indices = [i for i, include in enumerate(valid) if include]
        gains = [sum(line[0][i]-line[4][i] for line in a) for i in indices]
        out[name] = dict(n=len(gains), better=sum(v > 0 for v in gains),
                         worse=sum(v < 0 for v in gains), tied=gains.count(0),
                         gain=sum(gains)*10000/(len(gains)*3*UNIT) if gains else None)
    return out


def run(operation, expected=None):
    need(operation in ("freeze", "release", "check"))
    validate(log())
    need(counts() == [30647, 21592])
    sig = signature()
    if operation == "freeze":
        need(not (RULES.exists() or INPUTS.exists() or RESULT.exists()))
    if operation == "release":
        need(expected and RULES.exists() and digest(RULES.read_bytes()) == expected)
    panel = load()
    batches = inputs(INPUTS if operation == "check" else SEAL)
    choices = dict(method=sig, periods=plan(panel, batches))
    freeze(RULES, choices, operation == "freeze")
    print("choices", digest(RULES.read_bytes()), flush=True)
    if operation == "freeze":
        return
    freeze(INPUTS, batches, operation == "release")
    results = []
    for i, (batch, decisions) in enumerate(zip(batches, choices["periods"], strict=True)):
        result = score(panel, batch, decisions, 41137+i)
        result["subsets"] = subsets(result, batch)
        results.append(result)
    ok = all(r["fixed"]["passes"] for r in results)
    out = dict(periods=results, placement=ok,
               operational=ok and all(r["operational"] for r in results))
    need(signature() == sig)
    freeze(RESULT, out, operation == "release")
    print("placement", ok, "operational", out["operational"], digest(pack(out)))


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        run("check")
    elif sys.argv[1:] == ["--freeze"]:
        run("freeze")
    else:
        need(len(sys.argv) == 3 and sys.argv[1] == "--release")
        run("release", sys.argv[2])
