"""Counterfactual three-stage review of already reported paired comparisons."""
from collections import Counter
from dataclasses import replace
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))
from agent.scientist.evidence_lab.sequential_review import Comparison, Ledger, Policy

ORIGIN = "2df154e12bd035bfcf34bd2e696059778e357dd5d72c966f67848ca71a65050d"
SOURCE = HERE.parent / "learner-revision" / "operator.json"
OUT = HERE / "replay.json"
MICRO = 10**6
FAMILIES = dict(cumulative=Policy(), recent=Policy(weights=((1,), (0, 1), (0, 0, 1))))
METHODS = ("fixed", "learn", "unguarded", "rotate", "freeze")
ACTIONS = ("refuse", "withdraw", "restore", "retain")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def signature(item):
    return sha256(json.dumps(item, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def decode(row, slot):
    program = slot["program"]
    if program is None:
        need(row["action"] == "F" and row["offers"] is None and slot["error"], "missing receipt")
        return "invalid", None
    delta = [Q(x) - Q(y) for x, y in zip(row["new"], row["old"], strict=True)]
    need(len(delta) == 8 and slot["error"] is None, "paired groups")
    values = tuple((x+y)/2 for x, y in zip(delta[::2], delta[1::2], strict=True))
    need(values == tuple(Q(x)*w for x, w in zip(row["offers"], (2, 2, 1, 1), strict=True)),
         "recorded contrast")
    if program == row["incumbent"]:
        need(not any(delta), "same program changed the score")
        return "duplicate", None
    task = Comparison(signature(row["slot"]), signature(row["incumbent"]), signature(program))
    return task, tuple(round(x * MICRO) for x in values)


def choose(initial, history, mode):
    if mode == "fixed":
        return initial
    if mode == "freeze":
        return initial.calibrate(history[:1])
    if mode == "rotate":
        moved = history[1:] + history[:1]
        history = tuple(replace(r, follow_up=s.follow_up) for r, s in zip(history, moved, strict=True))
    if mode == "unguarded":
        return initial.propose(history)
    need(mode in ("learn", "rotate"), "unknown condition")
    return initial.calibrate(history)


def branch(path, data, initial, mode):
    state = Ledger(initial, learn=(mode in ("learn", "freeze")))
    results = []
    for g, row in enumerate(data["paths"][path], 1):
        slot = row["slot"]
        key, values = decode(row, data["slots"][slot])
        common = dict(path=path, generation=g, slot=slot)
        if values is None:
            need(g != 1, "a shared start must be valid")
            results.append(dict(**common, action=key, gain=0, opportunity=0, mandatory=0))
            continue
        rule = choose(initial, state.completed, mode)
        if mode in ("unguarded", "rotate"):
            state = state.revise(rule, learn=False)
        need(state.policy == rule, "checkpoint mismatch")
        a, b, c, d = values
        state = state.start(key, a).observe(key, "trial", b).observe(key, "monitor", c)
        vote = state.current(key)
        state = state.observe(key, "follow_up", d)
        final = state.completed[-1]
        if g == 1 and mode == "freeze":
            state = state.freeze()
        best = max(0, b, b+c, b+c+d)
        need(final.review == vote and sum(final.losses.values()) == best - final.realized, "accounting")
        results.append(dict(**common, action=vote.action, gain=final.realized, votes=list(vote.votes),
                            cuts=list(rule.cuts), evidence=list(values), losses=final.losses,
                            opportunity=best, mandatory=b+c+d))
    return results

def summarize(rows, fixed):
    paired = list(zip(rows, fixed, strict=True))
    need(all(r["slot"] == old["slot"] for r, old in paired), "contrast")
    diffs = [r["gain"] - old["gain"] for r, old in paired]
    losses = Counter()
    for r in rows:
        losses.update(r.get("losses", {}))
    total = sum(r["gain"] for r in rows)
    best = sum(r["opportunity"] for r in rows)
    need(sum(losses.values()) == best - total, "loss identities")
    return dict(n=len(rows), changed=sum(r["action"] != old["action"] for r, old in paired),
                better=sum(d > 0 for d in diffs), worse=sum(d < 0 for d in diffs),
                wins=sum(max(0, d) for d in diffs), harm=sum(max(0, -d) for d in diffs),
                counts=dict(Counter(r["action"] for r in rows)), sum_gain=total,
                full=sum(r["mandatory"] for r in rows), hindsight=best, losses=dict(losses),
                increment=sum(diffs), divisor=3*MICRO*len(rows))


def aggregate(table):
    def pick(method, selector):
        return [r for path in table[method].values() for r in path if selector(r)]
    subsets = dict(initial=lambda r:r["generation"] == 1 and r["path"].endswith("-linked"),
                   later=lambda r:r["generation"] > 1)
    for g in range(2, 6):
        subsets[f"G{g}"] = lambda r, g=g:r["generation"] == g
    for name in table["fixed"]:
        subsets[name] = lambda r, name=name:r["generation"] > 1 and r["path"] == name
    return {mode:{k:summarize(pick(mode, test), pick("fixed", test))
                  for k, test in subsets.items()} for mode in METHODS}


def replay():
    blob = SOURCE.read_bytes()
    need(sha256(blob).hexdigest() == ORIGIN, "source changed")
    source = json.loads(blob)
    use = Counter(row["slot"] for path in source["paths"].values() for row in path)
    need(len(source["paths"]) == 9 and all(len(p) == 5 for p in source["paths"].values())
         and set(use) == set(source["slots"]) and sorted(use.values()) == [1]*36 + [3]*3, "budget")
    output = {}
    for family, initial in FAMILIES.items():
        table = {mode:{k:branch(k, source, initial, mode) for k in source["paths"]} for mode in METHODS}
        first = {}
        for group in table.values():
            for path in group.values():
                r = {k:v for k,v in path[0].items() if k != "path"}
                need(first.setdefault(r["slot"],r) == r and use[r["slot"]] == 3, "shared start")
        output[family] = dict(summary=aggregate(table), records=table)
    return dict(source=ORIGIN, physical_calls=len(use), previous_budget=source["budget"],
                additional_calls=0, unit=MICRO, families=output)


if __name__ == "__main__":
    need(sys.argv[1:] in (["--record"], ["--verify"]), "mode")
    result = replay()
    raw = (json.dumps(result, separators=(",", ":"), sort_keys=True) + "\n").encode()
    if sys.argv[1] == "--record":
        with OUT.open("xb") as file:
            file.write(raw)
    need(not OUT.is_symlink() and OUT.read_bytes() == raw, "replay drift")
    for family, data in result["families"].items():
        print(family)
        for method, report in data["summary"].items():
            r = report["later"]
            print(method, r["n"], r["changed"], r["better"], r["worse"],
                  round(r["sum_gain"]/r["divisor"],8), round(r["increment"]/r["divisor"],8))
