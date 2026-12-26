"""Value of each type of selection error, using only sealed numerical records."""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
from pathlib import Path
from scripts.evidence_lab.check_sibling import act

HERE = Path(__file__).resolve().parents[2]/"docs/rsi/sibling-study"


def require(ok):
    if not ok:
        raise ValueError("Common revision loss mismatch")


def bank(ledger, target, record, unique):
    pay = record["packets_by_rule"]
    i = target-1
    seen = set()
    for g in range(2, 6):
        for arm in ("true", "sham", "local"):
            event = ledger["histories"][f"{target}-{arm}"][g-1]
            if unique and event["slot"] in seen:
                continue
            seen.add(event["slot"])
            obs = event["diff"]
            evidence = (20*sum(obs[:2]), *obs[2:6], 0, 0)
            source = "sham" if arm == "sham" else "true"
            old = pay[f"{source}_retained_{g-1}"][i]
            new = pay[f"{arm}_submitted_{g}"][i]
            yield evidence, [x-y for x, y in zip(new, old, strict=True)]


def losses(ledger, record, target_result, unique):
    size = 4*48*record["unit"]*record["packets"]
    ideal = Fraction()
    totals = [[Fraction() for _ in range(3)] for _ in range(5)]
    mistakes = [[0, 0, 0] for _ in range(5)]
    for t in range(1, 13):
        offers = list(bank(ledger, t, record, unique))
        require(len(offers) == target_result["target_counts"][t-1])
        for obs, delta in offers:
            good = sum(x for x in delta if x > 0)
            bad = -sum(x for x in delta if x < 0)
            ideal += Fraction(good, 12*len(offers)*size)
            for j in range(1, 13):
                if j == t:
                    continue
                for g, step in enumerate(ledger["histories"][f"{j}-true"]):
                    chosen = act(step["retained"], obs)
                    lost = bad if chosen == 2 else good
                    totals[g][chosen] += Fraction(lost, 132*len(offers)*size)
                    mistakes[g][chosen] += sum((x < 0 if chosen == 2 else x > 0) for x in delta)
    for i, row in enumerate(totals):
        key = f"g{i+1}"
        require(abs(float(ideal-sum(row)) - target_result["scores"][key]) < 1e-12)
        require(mistakes[i] == target_result["counts"][key]["mistakes"])
    change = [x-y for x, y in zip(totals[0], totals[-1], strict=True)]
    events = target_result["events"]
    require(abs(float(change[2]) - (events["avoided"]-events["introduced"])) < 1e-12)
    require(abs(float(sum(change[:2])) - (events["rescued"]-events["lost"])) < 1e-12)
    return dict(oracle=float(ideal), costs_RWA=[list(map(float, row)) for row in totals],
                saved_RWA=list(map(float, change)))


def read(name):
    return json.loads((HERE/name).read_bytes())


def verify(write=False):
    ledger, targets = read("ledger.json"), read("targets.json")
    result = {}
    for k in ("2021", "2020", "topics", "codes"):
        record = read(k+".json")
        result[k] = {key: losses(ledger, record, targets[k][key], key == "unique")
                     for key in ("logical", "unique")}
        print(k, [row["saved_RWA"] for row in result[k].values()])
    target = HERE/"costs.json"
    if write and not target.exists():
        with target.open("x", encoding="utf8", newline="\n") as f:
            print(json.dumps(result, sort_keys=True, indent=2), file=f)
    require(read(target.name) == result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    verify(parser.parse_args().write)
