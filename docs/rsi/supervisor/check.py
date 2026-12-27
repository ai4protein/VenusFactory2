"""Independent row-level replay from the public ledger. Run check.py REPORT.json."""

from fractions import Fraction
import json
from pathlib import Path
import sys


LEDGER = Path(__file__).resolve().parent.parent / "action-credit" / "ledger.json"
ARMS = ("inherit", "sham", "restart")
CONSTANT = {"accept": (True, True), "withdraw": (True, False), "refuse": (False, False)}
POLICIES = ("fixed", "joint", "entry", "continuation", "rotated", "last", *CONSTANT)


def require(condition, where):
    if not condition:
        raise ValueError(where)


def rational(s):
    require(isinstance(s, str), "Expected a rational string")
    return Fraction(s)


def score(b, c, enter, keep):
    action = ("A" if keep else "W") if enter else "R"
    values = {"A": (b + c) / 2, "W": b / 2, "R": Fraction(0)}
    value = values[action]
    regret = max(values.values()) - value
    trial = (b + max(0, c)) / 2
    entry_cost = max(0, -trial if enter else trial)
    later_cost = max(Fraction(0), -c if keep else c) / 2 if enter else Fraction(0)
    require(entry_cost + later_cost == regret, "Regret decomposition")
    return action, value, regret


def history(ledger, arm):
    """Check provenance of every recorded pair, then retain only observed periods."""
    lines = ledger["lines"]
    initial = lines["0-inherit"][0]["parent"]
    waves = [dict() for _ in range(5)]
    fields = ("x", "y", "b", "c", "x+y", "x+y+b", "b+c")
    zeros = dict.fromkeys((*fields, "all"), 0)
    for path in range(4):
        line = lines[f"{path}-{arm}"]
        require(len(line) == 5 and line[0] == lines[f"{path}-inherit"][0],
                f"{arm} path {path}: length or G1 mismatch")
        parent = initial
        for g, d in enumerate(line, 1):
            slot = f"g{g}-p{path}-" + ("common" if g == 1 else arm)
            require(d["generation"] == g and d["slot"] == slot, f"{slot}: ordering")
            require(d["parent"] == parent, f"{slot}: incumbent")
            audit = d["audit"]
            missing = d["submitted"] is None
            require(missing == (ledger["usage"][slot]["error"] is not None),
                    f"{slot}: delivery status")
            if missing:
                require(d["vote"] is None and audit is None and d["installed"] == parent,
                        f"{slot}: failure handling")
                continue
            x, y, b, c = map(rational, audit["periods"])
            waves[g - 1][path] = (x, y, b, c)
            zeros["all"] += int(not any((x, y, b, c)))
            for name, v in zip(fields, (x, y, b, c, x+y, x+y+b, b+c)):
                zeros[name] += int(v == 0)
            action, value, regret = score(b, c, x + y > 0, x + y + b > 0)
            require(d["vote"] == action and rational(audit["realized"]) == value
                    and rational(audit["regret"]) == regret, f"{slot}: fixed decision")
            installed = d["submitted"] if action == "A" else parent
            require(d["installed"] == installed, f"{slot}: installation")
            parent = initial if arm == "restart" else installed
    return waves, zeros


def positive(prior, records, key, stage):
    # The denominator is positive. Rebuild each mean directly from past cases.
    total = prior
    for wave in records:
        vals = []
        for e, b, outcome, forced in wave:
            if stage == "entry" and e == key:
                vals.append((b + forced * outcome) / 2)
            elif stage == "continuation" and (e, b > 0) == key:
                vals.append(outcome)
        if vals:
            total += sum(vals) / len(vals)
    return total > 0


def decisions(policy, prior, signal, b):
    if policy in CONSTANT:
        return CONSTANT[policy]
    e = signal > 0
    enter = e if policy in ("fixed", "continuation") else positive(
        signal / 2, prior, e, "entry")
    keep = signal + b > 0 if policy in ("fixed", "entry") else positive(
        (signal + b) / 3, prior, (e, b > 0), "continuation")
    return enter, keep


def replay(waves, policy):
    past, rows = [], []
    moved = []
    for g, wave in enumerate(waves, 1):
        prior = past[-1:] if policy == "last" else past
        # All forced decisions, including those on refusals, precede scoring.
        locked = {i: decisions(policy, prior, x + y, b)
                  for i, (x, y, b, _) in wave.items()}
        moved.append(0)
        completed = []
        for path in range(4):
            row = dict(g=g, path=path, action=None, forced=None, value="0", regret=None)
            rows.append(row)
            if path not in wave:
                continue
            x, y, b, c = wave[path]
            enter, forced = locked[path]
            action, value, regret = score(b, c, enter, forced)
            row.update(action=action, forced=forced, value=str(value), regret=str(regret))
            e = x + y > 0
            outcome = c
            if policy == "rotated":
                peers = sorted(i for i, (u, v, _, _) in wave.items() if (u + v > 0) == e)
                successor = peers[(peers.index(path) + 1) % len(peers)]
                outcome = wave[successor][3]
                moved[-1] += int(outcome != c)
            completed.append((e, b, outcome, forced))
        past.append(completed)
    return rows, moved


def verify(report):
    """Check six fields of all 540 scheduled rows, including failed slots."""
    ledger = json.loads(LEDGER.read_bytes())
    diagnostics = {}
    for arm in ARMS:
        waves, zeros = history(ledger, arm)
        summary = diagnostics[arm] = {"delivered": sum(map(len, waves)), "zeros": zeros}
        for policy in POLICIES:
            expected, moved = replay(waves, policy)
            if policy == "rotated":
                summary["rotated_c_changed"] = sum(moved)
                summary["rotated_c_changed_before_G5"] = sum(moved[:-1])
            rows = report["arms"][arm][policy]["rows"]
            require(isinstance(rows, list) and len(rows) == 20, f"{arm}/{policy}: row count")
            for want, got in zip(expected, rows):
                where = f"{arm}/{policy} G{want['g']} path {want['path']}"
                for key, v in want.items():
                    actual = got[key]
                    if key in ("value", "regret") and v is not None:
                        v, actual = rational(v), rational(actual)
                    require(type(v) is type(actual) and v == actual,
                            f"{where} {key}: expected {v}, got {actual}")
    return diagnostics


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -B check.py REPORT.json")
    print(json.dumps(verify(json.loads(Path(sys.argv[1]).read_bytes())), sort_keys=True))
