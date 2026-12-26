"""Post-hoc bidirectional coefficient exchange, using only numerical panels.

Run from the repository root with
python -E -S -B docs/rsi/direct-review/audit/axis_check.py
"""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from statistics import fmean


BASE = Path(__file__).resolve().parent.parent
STEPS = (0, -1, 1, -2, 2)
NEUTRAL = (0, 0, 0, 50, 0, 0, 0)
BOUNDS = ((0, 1200), (-3000, 3000), (-3000, 3000), (0, 100),
          (0, 1200), (-3000, 3000), (-3000, 3000))
YEARS = ("2023", "2022")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read(path, digest=None):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    check(digest is None or sha256(raw).hexdigest() == digest, "Digest mismatch: "+path.name)
    return json.loads(raw)


def observations(year, row, prior):
    group = Counter()
    for query, pools in enumerate(row["reviews"]):
        for start in (0, 3, 6):
            prefix = f"vf-direct-pairs-v1|{year}|{row['topic']}|{query}|{start}|"
            keys = [(sha256((prefix+str(i)).encode("ascii")).digest(), i) for i in range(16)]
            order = [i for _, i in sorted(keys)]
            for a, b in zip(order[::2], order[1::2], strict=True):
                xyz = tuple(pool[b]-pool[a] for pool in pools[start:start+3])
                group[(prior[a][b], *xyz)] += 1
    check(group.total() == 144, "Unexpected group size")
    return group


def historical(plan):
    totals, calibration = [0]*16, []
    for year, project in (("2025", "trial-learning"), ("2024", "generator-inheritance")):
        rows = read(BASE.parent/project/"panel.json", plan["sources"][year]["sha256"])["rows"]
        by_id = {r["topic"]: r for r in rows}
        order = sorted(by_id, key=lambda t: sha256(f"vf-direct-split-v1|{year}|{t}".encode("ascii")).digest())
        check(len(order) == len(rows) == 89 and order[:17] == plan["splits"][year]["prior"]
              and order[17:29] == plan["splits"][year]["calibration"], "Historical split mismatch")
        for topic in order[:17]:
            for query in by_id[topic]["reviews"]:
                for pool in query:
                    for i, value in enumerate(pool):
                        totals[i] += value
        calibration.extend((year, by_id[t]) for t in order[17:29])
    prior = [[round(Fraction(b-a, 34*6*9)) for b in totals] for a in totals]
    check(prior == plan["prior"], "Historical prior mismatch")
    sample = Counter()
    for year, row in calibration:
        sample.update(observations(year, row, prior))
    check(sample.total() == 24*144, "Wrong calibration count")
    return prior, sample


def loss(rule, group):
    p, gate, d, w, q, cut, e = rule
    total = 0
    for (h, x, y, z), n in group.items():
        trial = 100*(x-gate)+p*h > (100*d if h*x < 0 else 0)
        keep = trial and 100*(y-cut)+w*(x-y)+q*h > (100*e if h*y < 0 else 0)
        total += n*(max(0, -y if trial else y)+max(0, -z if keep else z))
    return total


def fit(axis, calibration):
    check(len(axis) == 7 and all(type(d) is int and abs(d) <= 1200 for d in axis),
          "Invalid direction")
    # A null hybrid direction, if produced by the exchange, still takes all five slots.
    rules = [[max(lo, min(hi, x+j*d)) for x, d, (lo, hi) in zip(NEUTRAL, axis, BOUNDS, strict=True)]
             for j in STEPS]
    scores = [loss(rule, calibration) for rule in rules]
    i = scores.index(min(scores))
    return dict(rule=rules[i], step=STEPS[i], scores=scores)


def exchanged(base, donor):
    return [donor[i] if i in (0, 4) else x for i, x in enumerate(base)]


def summarize(values):
    return dict(**values, g3_minus_g2=values["g3"]-values["g2"],
                g3_restored_minus_g3=values["g3_with_g2"]-values["g3"],
                g2_replaced_minus_g2=values["g2_with_g3"]-values["g2"],
                g3_restored_minus_g2=values["g3_with_g2"]-values["g2"])


def main():
    evaluation = read(BASE/"evaluation.json")
    frozen = read(BASE/"frozen.json", evaluation["frozen"])
    lock = read(BASE/"locked.json", frozen["locked"])
    plan = read(BASE/"dispatch.json", lock["dispatch"])["groups"]
    histories = read(BASE/"decisions.json", frozen["decisions"])["histories"]
    stored = read(BASE/"fits.json", frozen["fits"])["checkpoints"]
    prior, calibration = historical(plan)
    paths, fits = {}, {}
    # Complete every calibration before accessing the external numeric scores.
    for path in map(str, range(1, 7)):
        past = histories[path+"-learn"]
        second, third = [past[g-1]["retained"]["axis"] for g in (2, 3)]
        directions = dict(g2=second, g3=third, g3_with_g2=exchanged(third, second),
                          g2_with_g3=exchanged(second, third))
        fitted = fits[path] = {k: fit(d, calibration) for k, d in directions.items()}
        for g in (2, 3):
            baseline = stored[path+"-common_learn"][g]
            check(all(baseline[k] == v for k, v in fitted[f"g{g}"].items()),
                  f"Calibration mismatch on path {path} G{g}")
        paths[path] = dict(g3_action=past[2]["action"], g3_error=past[2]["error"],
                           retained_axis_g2=second, retained_axis_g3=third,
                           selected_steps={k: v["step"] for k, v in fitted.items()})

    panel = read(BASE/"panel.json", evaluation["panel"])
    original = read(BASE/"results.json", evaluation["results"])
    years = {}
    for year in YEARS:
        groups = [observations(year, r, prior) for r in panel[year]["rows"]]
        comparisons, yearly = 0, {}
        for path, fitted in fits.items():
            means = {}
            for name, model in fitted.items():
                vector = [loss(model["rule"], group)/(200*144) for group in groups]
                if name in ("g2", "g3"):
                    expected = original[year]["losses"]["common_learn"][path][int(name[1])]
                    check(vector == expected, f"Loss mismatch: {year}, path {path}, {name}")
                    comparisons += len(vector)
                means[name] = fmean(vector)
            yearly[path] = summarize(means)
        overall = {k: fmean(row[k] for row in yearly.values()) for k in fits["1"]}
        years[year] = dict(groups=len(groups), verified_endpoint_cells=comparisons,
                           by_path=yearly, means=summarize(overall))
    return dict(paths=paths, years=years,
                scope="Post-hoc diagnostic of retained learning directions at a common neutral seed. "
                      "Only direction entries 0 and 4 are exchanged within each path. All five steps "
                      "are refit on the same historical calibration, so a change can also alter the "
                      "selected step. Values are retrieval losses in percentage points, lower is better. "
                      "The analysis does not reconstruct alternative proposal histories or show that "
                      "these coefficients cause learning, generalization or degradation.")


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, allow_nan=False))
