"""Replay fixed offers. No model access and no alteration of the archive."""
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path

from learning import State, POLICIES

HERE = Path(__file__).resolve().parent
LEDGER = HERE.parent/"action-credit"/"ledger.json"
ARMS = ("inherit", "sham", "restart")
STAGES = ("missed", "harmful", "premature", "retained")


def require(ok, label):
    if not ok:
        raise ValueError(label)


def digest(path):
    return sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def score(action, forced, b, c):
    if action is None:
        require(b is None and c is None and forced is None, "incomplete action")
        return dict(value="0", regret=None, costs=None, missed_profitable=None)
    entry = action != "R"
    realized = {"A": (b+c)/2, "W": b/2, "R": Q()}[action]
    regret = max(Q(), b, b+c)/2 - realized
    q = b+max(Q(), c)
    costs = dict(missed=Q() if entry else max(Q(), q)/2,
                 harmful=max(Q(), -q)/2 if entry else Q(),
                 premature=max(Q(), c)/2 if action == "W" else Q(),
                 retained=max(Q(), -c)/2 if action == "A" else Q())
    require(sum(costs.values()) == regret, "regret decomposition")
    return dict(value=str(realized), regret=str(regret), costs={k:str(v) for k,v in costs.items()},
                missed_profitable=not entry and b+(c if forced else 0) > 0)


def summarize(rows):
    n = len(rows)
    known = [x for x in rows if x["action"] is not None]
    counts = Counter(x["action"] or "failed" for x in rows)
    total = sum((Q(x["value"]) for x in rows), Q())
    cost = {k:sum((Q(x["costs"][k]) for x in known), Q()) for k in STAGES}
    require(sum(cost.values()) == sum(Q(x["regret"]) for x in known), "total regret")
    return dict(scheduled=n, delivered=len(known), counts=dict(counts),
                mean=str(total/n), regret_sum=str(sum(cost.values())),
                cost_sum={k:str(x) for k,x in cost.items()},
                profitable_refusals=sum(x["missed_profitable"] for x in known))


def play(arm, policy, lines):
    state = State(policy)
    rows, periods = [], []
    for g in range(1, 6):
        group = [lines[f"{i}-{arm}"][g-1] for i in range(4)]
        expected = [f"g{g}-p{i}-" + ("common" if g == 1 else arm) for i in range(4)]
        require([x["slot"] for x in group] == expected, "allocation")
        require(all((x["submitted"] is None) == (x["audit"] is None) for x in group), "failure")
        samples = [tuple(map(Q,x["audit"]["periods"])) if x["audit"] else None for x in group]
        signals = tuple(x[:2] if x else None for x in samples)
        entry = state.begin(signals)
        b = tuple(x[2] if x else None for x in samples)
        trial = entry.trial(b)
        c = tuple(x[3] if x else None for x in samples)
        state = trial.finish(c)
        for i, original in enumerate(group):
            action, forced = trial.actions[i], trial.forced[i]
            costs = score(action, forced, b[i], c[i])
            if policy == "fixed":
                require(original["vote"] == action, "recorded vote")
                if original["audit"]:
                    for k in ("realized", "regret"):
                        require(original["audit"][k] == costs["value" if k == "realized" else k],
                                "archive return")
            rows.append(dict(g=g, path=i, slot=original["slot"], action=action, forced=forced,
                             entry_history=list(map(str,entry.used[i])),
                             keep_history=list(map(str,trial.used[i])), **costs))
        batch = state.history[-1]
        periods.append(dict(**summarize(rows[-4:]), rotated=batch.rotated_changes,
                          entry_groups=[[k,str(v)] for k,v in batch.entry],
                          keep_groups=[[*k,str(v)] for k,v in batch.keep]))
    return dict(rows=rows, generations=periods, later=summarize(rows[4:]))


def contrast(candidate, reference):
    a, b = candidate["rows"], reference["rows"]
    diff = [Q(x["value"])-Q(y["value"]) for x,y in zip(a,b,strict=True)]
    means = [sum(diff[i:i+4])/4 for i in range(0,20,4)]
    paths = [str(sum(diff[4+i::4])/4) for i in range(4)]
    require(sum(map(Q,paths))/4 == sum(diff[4:])/16, "path contributions")
    return dict(later=str(sum(diff[4:])/16), path_means=paths, generation=list(map(str,means)),
                early=str(means[2]-means[0]), late=str(means[4]-means[2]),
                changed=sum(x["action"] != y["action"] for x,y in zip(a[4:], b[4:],strict=True)),
                forced_changed=sum(x["forced"] != y["forced"] for x,y in zip(a[4:], b[4:],strict=True)))


def replay():
    require(digest(LEDGER) == "b0eb06f63a387772258c2aa5b542c2d994ef3c187b406d081a862d7c5202b97c",
            "ledger digest")
    lines = json.loads(LEDGER.read_bytes())["lines"]
    for i in range(4):
        require(all(lines[f"{i}-{arm}"][0] == lines[f"{i}-inherit"][0] for arm in ARMS),
                "shared delivery")
    arms, comparisons = {}, {}
    for arm in ARMS:
        values = {p:play(arm,p,lines) for p in POLICIES}
        arms[arm] = values
        controls = ("accept", "refuse", "withdraw")
        best = max(Q(values[k]["later"]["mean"]) for k in controls)
        comparisons[arm] = dict(
            joint_minus={k:contrast(values["joint"],v) for k,v in values.items() if k != "joint"},
            best_constant=[k for k in controls if Q(values[k]["later"]["mean"]) == best])
    rows = {r["slot"]:r for a in ARMS for r in arms[a]["fixed"]["rows"]}
    return dict(arms=arms, comparisons=comparisons, slots=len(rows),
                failures=sorted(s for s,r in rows.items() if r["action"] is None),
                sources={name:digest(HERE/name) for name in ("PROTOCOL.md","learning.py","replay.py")},
                ledger=digest(LEDGER))


if __name__ == "__main__":
    from check import verify
    result = replay()
    verify(result)
    blob = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    target = HERE/"results.json"
    if not target.exists():
        with target.open("xb") as f:
            f.write(blob)
    require(not target.is_symlink() and target.read_bytes().replace(b"\r\n", b"\n") == blob,
            "changed results")
    print(result["slots"], len(result["failures"]), digest(target))
