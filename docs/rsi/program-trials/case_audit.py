"""Post hoc check of program repairs and terminal differences on the frozen panel.

Run with python -B -S case_audit.py. Values are computed with rational
arithmetic. Only the displayed hit and score values are rounded.
"""

from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path


_LOCK = "dd8d9b3291f7a92671c956f3bc1894d6d29d42087aa4d5b04ba4138693936e59"
_ACTIONS = ("hold", "accept", "rollback")
_PARTS = ("sample", "edit", "gate")
_ARMS = ("neither", "generate", "approve", "both")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _locked(name, digest):
    raw = Path(__file__).with_name(name).read_bytes()
    _require(sha256(raw).hexdigest() == digest, "Unexpected digest for " + name)
    return json.loads(raw)


def _v(readings):
    return sum(map(F, readings[:3]))


def _display(value):
    return round(float(value), 10)


def _size(tree):
    if not isinstance(tree, list):
        return 1, 1
    children = [_size(t) for t in tree[1:]]
    return 1 + sum(n for n, _ in children), 1 + max(d for _, d in children)


def _feedback(previous, action):
    options = previous["options"]
    observed = {i: _v(row) for i, row in enumerate(previous["audit"]) if row is not None}
    alternatives = [j for j in (1, 2) if j in observed]
    witness = max(alternatives, key=observed.get) if alternatives and action == 0 else 0
    gap = max(F(), observed[witness] - observed[action])
    return gap, options[witness], options[action]


def _position(row):
    return dict(block=row["b"], line=row["l"], step=row["g"],
                prior=_ACTIONS[row["prior"]] if row["kind"] == "fork" else None)


def _repairs(rows, earlier, programs):
    bank = programs["bank"]
    counts = Counter()
    by_depth = Counter()
    limits = Counter(depth_only=0, nodes_only=0, both=0)
    grafts = Counter()
    mixes = []
    for row in rows:
        donor = bank[programs["donors"][row["l"]][row["g"]]]
        proposal = bank[row["candidate"]]
        parts = [k for k in _PARTS if donor[k] != proposal[k]]
        counts["rows"] += 1
        counts["revised_rows"] += bool(parts)
        counts["revised_modules"] += len(parts)
        counts["installed_revisions"] += bool(parts) and row["choice"] == 1
        if not parts:
            _require(row["fallback"] == 0, "Unexpected fallback")
            continue
        prev, action = earlier(row)
        gap, witness, loser = _feedback(prev, action)
        weight = round(gap * 1_000_000 / (1 + gap))
        _require(weight > 0, "No repair weight")
        n_grafts = 0
        for k in parts:
            target = bank[witness][k]
            _require(target != bank[loser][k] and target != donor[k], "Unchanged component")
            n1, d1 = _size(donor[k])
            n2, d2 = _size(target)
            depth, nodes = max(d1, d2) + 2, n1 + n2 + 5
            if depth > 8 or nodes > 48:
                reason = "both" if depth > 8 and nodes > 48 else (
                    "depth_only" if depth > 8 else "nodes_only")
                limits[reason] += 1
                by_depth[depth] += 1
                n_grafts += 1
                grafts[k] += 1
                _require(proposal[k] == target, "Wrong graft")
            else:
                expected = ["add", ["mul", (1_000_000-weight)/1_000_000, donor[k]],
                            ["mul", weight/1_000_000, target]]
                _require(proposal[k] == expected, "Wrong mixture")
                mixes.append(dict(**_position(row), component=k, depth=depth, nodes=nodes,
                                  weight_millionths=weight, installed=row["choice"] == 1))
        _require(row["fallback"] == n_grafts, "Wrong fallback count")
    return dict(counts, grafted_modules=sum(grafts.values()), grafts_by_component=dict(grafts),
                exceeded=dict(limits), attempted_depth_of_grafts=dict(by_depth),
                mixed_modules=len(mixes), installed_mixed_modules=sum(x["installed"] for x in mixes),
                mixtures=mixes)


def _details(row, action):
    scores = {}
    for i, program in enumerate(row["options"]):
        if program is not None:
            initial = _v(row["pilot"][i])
            score = F(row["vote"][i])
            scores[_ACTIONS[i]] = dict(program=program, pilot=_display(initial),
                                       correction=_display(score-initial), vote=_display(score))
    audit = row["audit"][action]
    return dict(action=_ACTIONS[action], scores=scores,
                audit=dict(first=_display(F(audit[0])), second=_display(F(audit[1])),
                           terminal=_display(F(audit[2])), inner_adoption=_display(F(audit[3])),
                           total=_display(_v(audit)), per_pair=_display(_v(audit)/3)))


def _comparison(pairs):
    counts = Counter()
    changed = []
    for before, after in pairs:
        a, b = before["choice"], after["choice"]
        v0, v1 = before["audit"][a], after["audit"][b]
        counts["pairs"] += 1
        counts["action_changed"] += a != b
        counts["executed_program_changed"] += before["options"][a] != after["options"][b]
        counts["total_changed"] += _v(v0) != _v(v1)
        if F(v0[2]) != F(v1[2]):
            changed.append(dict(**_position(after), delta=_display(F(v1[2])-F(v0[2]))))
    return dict(counts, terminal_changes=changed)


def audit():
    outputs = _locked("screen.lock", _LOCK)["outputs"]
    programs = _locked("programs.json", outputs["programs.json"])
    index = {}
    for b in range(13):
        name = f"block{b:02d}.json"
        for row in _locked(name, outputs[name]):
            _require(row["b"] == b, "Wrong block")
            if row["shift"]:
                continue
            key = (row["kind"], b, row["l"], row["g"], row["prior"], row["arm"])
            _require(key not in index, "Repeated cell")
            index[key] = row

    def earlier(row):
        b, line, prev = row["b"], row["l"], row["g"] - 1
        if row["kind"] == "fork":
            return index["spine", b, line, prev, -1, "assigned"], row["prior"]
        past = index["live", b, line, prev, -1, row["arm"]]
        return past, past["choice"]

    out = {}
    for kind in ("fork", "live"):
        # Forks cover steps 3 and 4. The live comparison excludes the
        # common start, where no earlier error is available.
        keys = [k[:-1] for k in index if k[0] == kind and k[3] > 1 and k[-1] == "both"]
        _require(len(keys) == (234 if kind == "fork" else 117), "Incomplete panel")
        comparison = _comparison((index[k+("neither",)], index[k+("both",)]) for k in keys)
        arms = {arm: _repairs([index[k+(arm,)] for k in keys], earlier, programs)
                for arm in ("generate", "both")}
        out[kind] = dict(repairs=arms, both_minus_neither=comparison)

    events = out["fork"]["both_minus_neither"]["terminal_changes"]
    _require(len(events) == 1, "Expected one paired terminal change")
    case = events[0]
    k = ("fork", case["block"], case["line"], case["step"], _ACTIONS.index(case["prior"]))
    previous, assigned = earlier(index[k+("both",)])
    gap, witness, _ = _feedback(previous, assigned)
    # Override the spine action, leaving its pilot and audit menu unchanged.
    prior = _details(previous, assigned)
    prior.update(gap=_display(gap), witness=witness, witness_audit_total=_display(
        _v(previous["audit"][previous["options"].index(witness)])))
    arms = {}
    for arm in _ARMS:
        row = index[k+(arm,)]
        choices = [i for i, v in enumerate(row["vote"]) if v is not None]
        _require(max(choices, key=lambda i: F(row["vote"][i])) == row["choice"], "Bad vote")
        arms[arm] = _details(row, row["choice"])
    out["terminal_case"] = dict(**case, assigned_step=prior, next_step=arms)
    return out


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, sort_keys=True))
