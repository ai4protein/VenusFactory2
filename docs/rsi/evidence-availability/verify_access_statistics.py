"""Independent table reader and optional direct-index crossed resampling."""
from collections import Counter, defaultdict
from fractions import Fraction
import sys

from availability import HERE, document, need, read, sha
from verify_access_score import rows

ARMS = ["paired", "displaced", "withheld"]
METRICS = ("C D A J J_zero J_blind E F P E_zero E_blind E_cold basic rich binned K B pooled "
           "J_best J_keep J_prefix J_regret E_steps E_regret").split()
SEEDS = {"text": 290042, "supplements": 290041}
UNIT = 16_000_000


def calculations(table):
    """Return integer numerators, each with denominator 160,000,000."""
    for metric, family in (("A", "learning"), ("D", "learning"), ("J", "decisions")):
        direction = 1 if metric == "A" else -1
        observed = [direction*table["paired", g][metric] for g in range(1, 6)]
        for j, name in enumerate(("G1", "displaced", "withheld")):
            control = observed[0] if j == 0 else direction*table[name, 5][metric]
            yield (family, metric, name, "gain"), (observed[4]-control)*10
        slope = sum((i-2)*value for i, value in enumerate(observed))
        yield (family, metric, "slope", "positive"), slope
        yield (family, metric, "G3", "positive"), (observed[4]-observed[2])*10
        for i, (a, b) in enumerate(zip(observed, observed[1:]), 1):
            yield (family, metric, "G%d-G%d" % (i+1, i), "noninferior"), (b-a)*10
    later = table["paired", 5]
    yield ("learning", "C", "G1", "noninferior"), 10*(table["paired", 1]["C"]-later["C"])
    for source in ("G1", "G3", "displaced", "withheld", "F", "P", "D", "K", "B"):
        if source.startswith("G"):
            control = table["paired", int(source[1])]["E"]
        elif source in ARMS:
            control = table[source, 5]["E"]
        else:
            control = later[source]
        yield ("procedure", "E", source, "gain"), 10*(control-later["E"])


def extract(raw, n, means):
    data = defaultdict(dict)
    status, aggregated = {}, Counter()
    for row in rows(raw):
        i, b = int(row.pop("journal")), int(row.pop("block"))
        key = row.pop("arm"), int(row.pop("generation"))
        need(0 <= i < n and 0 <= b < 12 and key[0] in ARMS and key[1] in range(1, 6))
        flags = row.pop("own"), row.pop("previous")
        need(set(flags) <= {"0", "1"} and status.setdefault(i, flags) == flags)
        need(set(row) == set(METRICS))
        values = {k: int(v) for k, v in row.items()}
        need(values["C"]-values["D"] == values["A"])
        need(values["J"]-values["J_best"] == values["J_regret"])
        need(key not in data[b, i])
        data[b, i][key] = values
        for k, v in values.items():
            aggregated[key, k] += v
    need(len(data) == 12*n and all(len(v) == 15 for v in data.values()))
    for table in data.values():
        need(table["paired", 1] == table["displaced", 1] == table["withheld", 1])
    found = set()
    for entry in means:
        k = entry["arm"], int(entry["generation"])
        need(k not in found and k in data[0, 0])
        found.add(k)
        need(set(entry) == {"arm", "generation", "task", *METRICS})
        for m in METRICS:
            rounded(entry[m], Fraction(aggregated[k, m], 12*n*UNIT))
    need(len(found) == 15)
    matrices = {}
    for (b, i), table in data.items():
        if not matrices:
            matrices = {key: [[0]*n for _ in range(12)] for key, _ in calculations(table)}
        for key, value in calculations(table):
            matrices[key][b][i] = value
    need(len(matrices) == 37)
    return matrices, status


def bootstrap(matrices, n, seed, repetitions):
    """Gather repeated rows and columns explicitly, without a frequency table or float products."""
    import numpy as np
    rng = np.random.Generator(np.random.PCG64(seed))
    rows_used = rng.integers(0, 12, (repetitions, 12), dtype="int64")
    cols_used = rng.integers(0, n, (repetitions, n), dtype="int64")
    table = np.stack(list(matrices.values()), axis=-1).astype("int64")
    outcomes = np.zeros((repetitions, len(matrices)), dtype="int64")
    for start in range(0, repetitions, 64):
        stop = min(repetitions, start+64)
        selected = table[rows_used[start:stop]].sum(axis=1)
        journals = cols_used[start:stop]
        outcomes[start:stop] = selected[np.arange(stop-start)[:, None], journals].sum(axis=1)
    return {label: outcomes[:, j] for j, label in enumerate(matrices)}


def interpolated(sample, q):
    x = Fraction(q, 40)*(len(sample)-1)
    i = int(x)
    return int(sample[i])+(x-i)*(int(sample[min(i+1, len(sample)-1)])-int(sample[i]))


def rounded(text, fraction):
    need(abs(Fraction(text)-fraction) <= Fraction(51, 10**14), "different rounded estimate")


def confirm(summary, entries, matrices, status, *, repeat):
    n = len(status)
    denominator = 10*UNIT*12*n
    need(summary["denominator"] == denominator and summary["scale"] == UNIT and summary["groups"] == n)
    need(summary["blocks"] == 12 and summary["quantile_factor"] == 40)
    need(len(entries) == len(matrices) == len(summary["contrasts"]))
    seen, results = set(), defaultdict(list)
    generated = bootstrap(matrices, n, summary["seed"], summary["samples"]) if repeat else {}
    for line in entries:
        index = tuple(line[k] for k in ("family", "metric", "reference", "criterion"))
        need(index in matrices and index not in seen)
        seen.add(index)
        name = index[1]+"_"+index[2]
        facts = summary["contrasts"][name]
        contributions = list(map(sum, matrices[index]))
        total = sum(contributions)
        need(facts["total"] == total and facts["by_block"] == contributions)
        need(int(line["positive_blocks"]) == sum(b > 0 for b in contributions))
        point = Fraction(total, denominator)
        rounded(line["estimate"], point)
        omission = [sum(contributions[:b]+contributions[b+1:]) for b in range(12)]
        need(omission == facts["leave_one_out"])
        for key, value in (("omit_low", min(omission)), ("omit_high", max(omission))):
            rounded(line[key], Fraction(value, n*11*10*UNIT))
        for j, subset in enumerate(("own_free", "both_free"), 1):
            included = [k for k, tags in status.items() if "1" not in tags[:j]]
            amount = sum(row[k] for row in matrices[index] for k in included)
            need([len(included), amount] == facts["retained"][j-1])
            need(int(line[subset+"_n"]) == len(included))
            if included:
                rounded(line[subset], Fraction(amount, len(included)*12*10*UNIT))
            else:
                need(line[subset] == "")
        bounds = [Fraction(k, 40*denominator) for k in facts["percentile_numerators"]]
        lo, hi = bounds
        need(lo <= hi)
        rounded(line["lo"], lo)
        rounded(line["hi"], hi)
        if repeat:
            sample = generated[index]
            need(facts["draws"] == sha(sample.astype("<i8").tobytes()))
            values = sorted(sample.tolist())
            need(bounds == [interpolated(values, k)/denominator for k in (1, 39)])
        margin = Fraction(1, 500)
        valid = {"gain": point >= margin and lo > 0, "noninferior": lo > -margin, "positive": lo > 0}[index[-1]]
        need(line["passed"] == str(int(valid)))
        results[index[0]].append(valid)
    families = {k: dict(met=sum(v), required=len(v), passed=all(v)) for k, v in results.items()}
    need(families == summary["families"])
    return families


def inspect(key, resample):
    seal = document(HERE/"statistics.lock", key)
    stage = document(HERE/"measurements.lock", seal["measured"])
    digests = seal["results"]
    facts = document(HERE/"statistics.json", digests["statistics.json"])
    means = list(rows(read(HERE/"means.csv", digests["means.csv"])))
    contrasts = list(rows(read(HERE/"comparisons.csv", digests["comparisons.csv"])))
    need(len(means) == 30 and len(contrasts) == 74 and set(facts["tasks"]) == set(SEEDS))
    verified = []
    for task, seed in SEEDS.items():
        plan = stage["tasks"][task]
        info = facts["tasks"][task]
        need(info["samples"] == 50000 and info["seed"] == seed)
        data = read(HERE/f"cells_{task}.csv", plan["files"]["cells"])
        matrices, overlap = extract(data, plan["summary"]["positions"], [m for m in means if m["task"] == task])
        entries = [line for line in contrasts if line["task"] == task]
        groups = confirm(info, entries, matrices, overlap, repeat=resample)
        verified.append(groups)
        print(task, "resampled" if resample else "read", len(matrices), "contrasts", groups, flush=True)
    accepted = {k: all(record[k]["passed"] for record in verified) for k in verified[0]}
    need(facts["joint"] == accepted)
    return seal["measured"], accepted


if __name__ == "__main__":
    need(len(sys.argv) == 2 or len(sys.argv) == 3 and sys.argv[2] == "--resample")
    print("checked", inspect(sys.argv[1], len(sys.argv) == 3))
