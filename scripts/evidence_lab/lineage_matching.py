"""Secondary attribution of withdrawal gains under common admissions."""
import argparse
from collections import Counter
from fractions import Fraction
from math import lcm
from pathlib import Path
from random import Random
from scripts.evidence_lab import (
    evaluate_lineage as study, lineage_supervision as sup, lineage_tables,
    check_lineage_matching as action_check, check_lineage_targeting as interval_check,
)

BASE = study.BASE
PATHS = sup.PATHS
JUDGES = ("g1", "g2", "g3", "g4", "g5", "blind", "mixed", "fixed")
REFERENCES = ("g1", "mixed", "blind", "fixed", "zero")
STRATA = [(arm, level) for arm in study.run.ARMS for level in ("low", "high")]
BOUNDARY = 800000
DRAWS = 24000
SEED = 852014
UNIT = sup.SUPERVISOR
check = study.check


def make_row(path, block, judge, stratum, values, marks):
    removed = [z for z, i in zip(values, marks, strict=True) if i]
    return dict(path=path, block=block, judge=judge, donor=stratum[0], stratum=stratum[1],
                n=len(values), withdrawn=len(removed), z=sum(values), saved=-sum(removed),
                helpful=sum(v < 0 for v in removed), harmful=sum(v > 0 for v in removed),
                positive=sum(v > 0 for v in values), negative=sum(v < 0 for v in values))


def center(marks):
    """An integer representation of n times the withdrawal indicator minus its mean."""
    total = sum(marks)
    return tuple(len(marks)*x-total for x in marks)


def strata(packet, path):
    parts = {key: [] for key in STRATA}
    n = 0
    for key, (a, b, c, _) in packet.items():
        origin, arm, _ = key.split("-")
        if origin == path:
            continue
        n += 1
        if sum(a) > 0:
            parts[arm, "low" if sum(a) <= BOUNDARY else "high"].append((a, b, sum(c)))
    check(n == 176, "Offer bank")
    return parts


def summarize_stratum(row, values):
    """Raw units before dividing by the common number of offers and periods."""
    n, k = row["n"], row["withdrawn"]
    actual = row["saved"]
    expected = Fraction(-k*row["z"], n or 1)
    best = -sum(sorted(values)[:k])
    worst = -sum(sorted(values, reverse=True)[:k])
    check(worst <= actual <= best and worst <= expected <= best, "Attribution bounds")
    return dict(actual=actual, expected=expected, selection=actual-expected,
                best=best-expected, worst=worst-expected, strata=int(n > 0),
                variable=int(0 < k < n), two_signs=int(row["positive"] and row["negative"] > 0),
                informative=int(0 < k < n and min(row["positive"], row["negative"]) > 0),
                trials=n, withdrawals=k, helped=row["helpful"], harmed=row["harmful"])


def attribute(scores, ledger):
    bank = sup.trials(scores)
    blocks = scores["groups"]//6
    gates = {p:sup.judges(ledger["histories"], p) for p in PATHS}
    all_rows = []
    statistics = {k:Counter() for k in JUDGES}
    support = {k:set() for k in REFERENCES}
    matrices = {k:[[] for p in PATHS] for k in REFERENCES}
    for j, packet in enumerate(sup.scenarios(bank, scores["groups"], sup.PRIMARY), 1):
        for i, p in enumerate(PATHS):
            cell = Counter()
            for key, trials in strata(packet, p).items():
                values = [z for _, _, z in trials]
                labels = {"zero":(0,)*len(trials)}
                for judge in JUDGES:
                    marks = [int(not study.run.policy.retain(gates[p][judge], a, b))
                             for a, b, _ in trials]
                    row = make_row(p, j, judge, key, values, marks)
                    all_rows.append(row)
                    d = summarize_stratum(row, values)
                    statistics[judge].update(d)
                    cell[judge] += d["selection"]
                    labels[judge] = center(marks)
                if any(v > 0 for v in values) and any(v < 0 for v in values):
                    for k in REFERENCES:
                        if labels[k] != labels["g5"]:
                            support[k].add((p, j))
            for k in REFERENCES:
                matrices[k][i].append(cell["g5"]-cell[k])
    audit = action_check.verify(scores, ledger, all_rows)
    report = {}
    for judge, d in statistics.items():
        check(d["selection"] == d["actual"]-d["expected"], "Frequency accounting")
        check(d["trials"] == audit["eligible_trials"], "Common admissions")
        report[judge] = {k:float(Fraction(v)/(12*blocks*UNIT))
                         if k in ("actual","expected","selection","best","worst") else v
                         for k,v in d.items()}
    overlap = {}
    for k,pairs in support.items():
        paths = len({p for p, _ in pairs})
        sets = len({j for _, j in pairs})
        overlap[k] = dict(paths=paths, blocks=sets, cells=len(pairs), eligible=paths>=8 and sets>=4)
    return all_rows, matrices, dict(judges=report, support=overlap, actions_verified=audit)


def estimate(matrices, draws=DRAWS):
    check(set(matrices) == set(REFERENCES) and type(draws) is int and draws >= 2, "Design")
    n = len(matrices["g1"][0])
    check(1 <= n <= 16, "Block count")
    converted = {}
    scales = {}
    for key, matrix in matrices.items():
        check(len(matrix) == 12 and all(len(row) == n for row in matrix), "Unpaired cells")
        common = lcm(*(v.denominator for row in matrix for v in row))
        scaled = [[int(v*common) for v in row] for row in matrix]
        converted[key] = scaled
        scales[key] = common*UNIT*12*n
    rng = Random(SEED)
    samples = {k:[] for k in matrices}
    for _ in range(draws):
        paths = list(Counter(rng.randrange(12) for _ in PATHS).items())
        groups = list(Counter(rng.randrange(n) for _ in range(n)).items())
        indices = [(i,j,u*v) for i,u in paths for j,v in groups]
        for k, data in converted.items():
            samples[k].append(sum(data[i][j]*weight for i,j,weight in indices))
    output = {}
    for k, numbers in samples.items():
        numbers.sort()
        def bound(q):
            start, left = divmod((draws-1)*q,400)
            return (numbers[start]*(400-left)+numbers[start+1]*left)/(400*scales[k])
        output[k] = dict(pp=sum(map(sum, converted[k]))/scales[k], adjusted=[bound(1), bound(399)])
    return output


def spec():
    sources = (Path(__file__), Path(action_check.__file__), Path(interval_check.__file__),
               Path(lineage_tables.__file__), BASE/"MATCHING.md", BASE/"methods.json")
    return dict(sha256={p.relative_to(study.ROOT).as_posix():study.digest(p) for p in sources},
                seed=SEED, draws=DRAWS, boundary=BOUNDARY, unit=UNIT)


def seal():
    study.quiet()
    check(not (BASE/"frozen.json").exists(), "Development already closed")
    study.record("methods",study.methods(),False)
    print("Withdrawal attribution",study.record("matching_methods",spec(),True),flush=True)


def run(create=False):
    study.record("matching_methods",spec(),False)
    study.record("methods",study.methods(),False)
    def load(name):
        return study.read(BASE/(name+".json"))
    def matches(d,k,name):
        check(d[k]==study.digest(BASE/(name+".json")), "Mismatched "+name)
    evidence=load("evaluation")
    matches(evidence,"freeze","frozen")
    matches(load("frozen"),"calls","locked")
    matches(load("locked"),"decisions.json","decisions")
    ledger=load("decisions")
    years={}
    tables={}
    for y in study.YEARS:
        name=y+"_rank"
        matches(evidence,name,name)
        rows, matrices, result=attribute(load(name),ledger)
        estimates=estimate(matrices)
        audit=interval_check.verify(rows,estimates)
        for k,value in estimates.items():
            left,right=value["adjusted"]
            value["passed"]=right>left>0 and result["support"][k]["eligible"]
            difference=result["judges"]["g5"]["selection"]-(
                0 if k=="zero" else result["judges"][k]["selection"])
            check(abs(difference-value["pp"])<1e-12, "Attribution total")
        years[y]=dict(result,estimates=estimates,intervals_verified=audit,
                      passed=all(x["passed"] for x in estimates.values()))
        tables[y]=rows
        print(y, "withdrawal targeting", years[y]["passed"],flush=True)
    lineage_tables.export(tables,BASE/"matching",create)
    results=dict(years=years, supported=all(d["passed"] for d in years.values()),
                 inputs={key:study.digest(BASE/(key+".json")) for key in ("evaluation","matching_methods")},
                 tables={y:study.digest(BASE/"matching"/(y+".csv")) for y in study.YEARS})
    print("Attribution",study.record("targeting",results,create),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    options=parser.add_mutually_exclusive_group()
    options.add_argument("--seal",action="store_true")
    options.add_argument("--write",action="store_true")
    args=parser.parse_args()
    if args.seal:
        seal()
    else:
        run(args.write)
