"""Reconcile shared starts, actual usage and changes to the six functions."""
from datetime import datetime
from math import fsum
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from source import AREA, require
from study_runtime import editions as e, SERIES
import alert_protocol as protocol
import routing
import usage
import resource_use as calculator


require(Path(calculator.__file__).resolve().parent == SERIES)
OUTPUT = AREA/"writing.json"
LOCK = AREA/"writing.lock"


def changed(rows):
    prior, edits = {}, {}
    for r in rows:
        k = r["case"]
        require(k not in prior)
        old = routing.predecessors(*routing.decode(k))
        before = next((prior[c] for c in reversed(old) if prior[c] is not None), routing.verify.ZERO)
        rule = r["rule"]
        edits[k] = None if rule is None else sorted(n for n in before if before[n] != rule[n])
        prior[k] = rule
    return edits


def totals(rows):
    need = [k for g in routing.ROUNDS for batch in routing.groups(g) for k in batch]
    require([x["case"] for x in rows] == need and len(rows) == len(set(need)) == 153)
    changes = changed(rows)

    def measure(items, n):
        require(len(items) == n)
        summary = calculator.resource(items)
        require(summary["tokens"]["total_tokens"]["missing"] == 0)
        require(summary["status"].keys() <= {"valid", "invalid_expression"})
        return dict(usage=summary, edits=calculator.alterations(items, changes))

    def arm(x):
        return routing.decode(x["case"])[1]

    phases, arms, cumulative = {}, {}, {}
    first = [x for x in rows if arm(x) == "shared"]
    for g in routing.ROUNDS:
        selection = [x for x in rows if routing.decode(x["case"])[2] == g]
        phases[f"G{g}"] = measure(selection, 9 if g == 1 else 36)
        for name in routing.arms(g):
            batch = [x for x in selection if arm(x) == name]
            phases[f"{name}.G{g}"] = measure(batch, 9)
    for name in routing.ARMS:
        separate = [x for x in rows if arm(x) == name]
        arms[name] = measure(separate, 36)
        cumulative[name] = measure(first+separate, 45)
    result = measure(rows, 153)
    for key in calculator.TOKEN_FIELDS:
        def used(summary):
            return summary["usage"]["tokens"][key]
        for field in ("measured", "missing"):
            def value(record):
                return used(record)[field] or 0
            actual = value(result)
            shared = value(phases["G1"])
            require(actual == shared+sum(value(row) for row in arms.values()))
            require(actual == sum(value(row) for row in cumulative.values())-3*shared)
            require(actual == sum(value(phases[f"G{g}"]) for g in range(1, 6)))
    return dict(overall=result, generations=phases, after_first=arms,
                including_shared=cumulative, modifications=changes)


def times():
    launches = []
    previous = None
    for g in routing.ROUNDS:
        all_events = e.document(protocol.files(g)[1])["events"]
        for begin, end in zip(all_events[::2], all_events[1::2], strict=True):
            require(begin["event"] == "reserved" and end["event"] == "terminal")
            t, v = [datetime.fromisoformat(z["utc"]) for z in (begin, end)]
            require(t <= v and (previous is None or t >= previous))
            launches.append(dict(generation=g, index=begin["index"], start=begin["utc"],
                                 end=end["utc"], seconds=round((v-t).total_seconds(), 6)))
            previous = v
    require(len(launches) == 51)
    first = datetime.fromisoformat(launches[0]["start"])
    return dict(trios=launches, measured_seconds=round(fsum(r["seconds"] for r in launches), 6),
                elapsed_seconds=round((previous-first).total_seconds(), 6))


def budget(design, last):
    spec = protocol.locked(design)
    rows, _ = usage.earlier(6, design, last, spec)
    return dict(design=design, last=last, clock=times(), **totals(rows))


def record(design, last, create):
    data = budget(design, last)
    files = e.ledger([AREA/"alert_budget.py", AREA/"test_alert_budget.py", SERIES/"resource_use.py"])
    if create:
        require(not OUTPUT.exists() and not LOCK.exists())
    pin = protocol.save(OUTPUT, data, create)
    return protocol.save(LOCK, dict(design=design, last=last, log=pin, methods=files), create)


if __name__ == "__main__":
    require(len(sys.argv) == 4 and sys.argv[1] in ("--record", "--check"))
    sys.addaudithook(e.offline)
    print("usage", record(routing.digest(sys.argv[2]), routing.digest(sys.argv[3]), sys.argv[1] == "--record"))
