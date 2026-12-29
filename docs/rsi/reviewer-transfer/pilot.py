"""Planning sensitivity using only the earlier, already public study."""
from math import ceil
from statistics import NormalDist, stdev
import json
import sys

from bench import archive, act, blinded, mask
from frame import ARCHIVE, HERE, digest, hashed, need, pack, save
from measure import UNIT, outcomes
from controls import blind
from inference import _differences
from menu import close
from project import load


def estimate():
    panel = load()
    released = (ARCHIVE / "evaluation.json").read_bytes()
    need(digest(released) == json.loads((ARCHIVE / "flow.json").read_bytes())["held"])
    rows = [j for group in json.loads(released) for j in group]
    # Old identity keys are unnecessary. Use public journal positions for ties.
    orders = [sorted(range(9), key=lambda m: hashed(f"pilot/{j}/{m}")) for j in range(len(rows))]
    x, sets, models = blinded(panel, mask([rows])[0], orders)
    choices = act(x, *archive())
    cases = []
    for row, order in zip(rows, orders, strict=True):
        real, _ = close(row, row, panel["prior"], models, sets)
        cases.append(tuple(real[i] for i in order))
    need(blind(cases) == x)
    old = json.loads((ARCHIVE / "result.json").read_bytes())
    free = outcomes("free", choices, cases, orders, 1)
    for arm, records in old["summary"].items():
        for entry, reference in zip(free["arms"][arm], records, strict=True):
            expected = entry["summary"]
            need(expected["selected"] == reference["selected"])
            need(abs(expected["loss"]-reference["loss"]) < 1e-7)
    fixed = outcomes("fixed", choices, cases, orders, 1)
    threshold = NormalDist().inv_cdf(1-0.05/20) + NormalDist().inv_cdf(0.80)
    result = {}
    for name, line_values in _differences(fixed["losses"], fixed["static"]):
        values = [sum(point)*10000/(3*UNIT) for point in zip(*line_values, strict=True)]
        sd = stdev(values)
        result[name] = dict(mean=sum(values)/len(rows), sd=sd, at64=threshold*sd/8,
                            required_for_one=ceil((threshold*sd)**2))
    return dict(journals=len(rows), material=fixed["opportunity"]["material"],
                free=free["gains"], fixed=fixed["gains"], sensitivity=result)


if __name__ == "__main__":
    need(sys.argv[1:] in (["--write"], ["--check"]))
    report = estimate()
    path = HERE / "pilot.json"
    if sys.argv[1] == "--write":
        save(path, report)
    need(path.read_bytes() == pack(report))
    print(digest(pack(report)))
