"""Exploratory fixed-count comparison after inspecting the held contrasts."""
from collections import Counter, defaultdict
from fractions import Fraction
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from menu import ARMS, DEN, SCALE, close, digest, menus, need, pack, policies, save
from project import load


def sum_block(rows):
    """Sum loss under keeping, a uniform permutation and observed decisions."""
    need(len(rows) > 0)
    counts = Counter(action for _, action in rows)
    need(set(counts) <= {0, 1, 2})
    keep = sum(cost[0] for cost, _ in rows)
    expected = Fraction(sum(counts[k] * sum(cost[k] for cost, _ in rows)
                            for k in counts), len(rows))
    actual = sum(cost[action] for cost, action in rows)
    return keep, expected, actual


def component(groups, choices, condition):
    """One line and one generation. Permute only within group and menu."""
    cells = defaultdict(list)
    j = 0
    for wave, journals in enumerate(groups):
        for journal in journals:
            for m, (case, action) in enumerate(zip(journal, choices[j], strict=True)):
                # RMS shifts are visible when choosing, prior to seeing labels.
                mask = tuple(z > 0 for z in case.features[6:8]) if condition else ()
                cells[wave, m, mask].append((case.losses, action))
            j += 1
    need(j == len(choices))
    total = sum(map(len, cells.values()))
    need(total > 0)
    k, p, a = map(sum, zip(*(sum_block(rows) for rows in cells.values()), strict=True))
    unit = Fraction(SCALE, total * DEN)
    return (k - p) * unit, (p - a) * unit, (k - a) * unit


def summarize(values):
    mix, timing, gain = [sum(v) / len(values) for v in zip(*values, strict=True)]
    need(mix + timing == gain)
    return dict(mix=float(mix), timing=float(timing), gain=float(gain),
                lines=[[float(x) for x in v] for v in values])


def measure():
    def read(name):
        return json.loads((ROOT / (name + ".json")).read_bytes())

    held = read("evaluation")
    info = read("flow")
    need(digest(pack(held)) == info["held"] and list(map(len, held)) == info["sizes"][4:])
    panel = load()
    sets = menus(True)
    models = policies(panel, dict.fromkeys(v for group in sets for v in group))
    groups = [[close(row, row, panel["prior"], models, sets)[0]
               for row in wave] for wave in held]
    decisions = read("decisions")["arms"]
    result = read("result")
    keep = result["fixed"]["keep"]["loss"]
    output = {}
    for key, condition in (("same_menu", False), ("same_menu_and_shifts", True)):
        data = {}
        for arm in ARMS:
            results = []
            for g in range(5):
                parts = [component(groups, path[g], condition) for path in decisions[arm]]
                need(len(parts) == 3)
                row = summarize(parts)
                need(abs(row["gain"] + result["summary"][arm][g]["loss"] - keep) < 1e-7)
                results.append(row)
            data[arm] = results
        output[key] = data
    return output


if __name__ == "__main__":
    need(sys.argv[1:] in (["--write"], ["--check"]))
    data = measure()
    path = HERE / "targeting.json"
    if sys.argv[1:] == ["--write"]:
        save(path, data)
    need(path.read_bytes() == pack(data))
    print(digest(pack(data)))
