"""Standalone check of the published crossed analysis. Uses only JSON, NumPy and hashlib."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
LAYOUT = {"same": (108, 49, 250512), "other": (118, 55, 250513)}
SECTIONS = ("succession", "history", "persistence", "evolving")
KEYS = ("writers", "journals", "both")
TESTS = (
    "S_change", "S_foreign", "S_vs_displaced", "S_vs_withheld", "S_vs_base", "S_vs_cumulative",
    "F_change", "L_change", "L_foreign", "L_final", "L_vs_displaced", "L_vs_withheld",
    "S_to_2", "L_to_2", "S_to_3", "L_to_3", "S_to_4", "L_to_4", "S_to_5", "L_to_5",
    "N_vs_static", "N_vs_latest", "N_vs_greedy", "N_vs_frozen", "N_vs_coupled", "N_vs_cumulative",
    "N_vs_no_review_return", "N_vs_no_rank_return", "N_vs_linear", "N_vs_quadratic",
    "N_vs_displaced", "N_vs_withheld",
)


def require(ok):
    if not ok:
        raise ValueError("independent inference discrepancy")


def document(name, digest):
    path = HERE / name
    require(path.is_file() and path.resolve() == path)
    data = path.read_bytes()
    require(sha256(data).hexdigest() == digest)
    return json.loads(data)


def picks(n, seed):
    random = np.random.Generator(np.random.PCG64(seed))
    return random.integers(n, size=(50_000, n), dtype=np.int64)


def sample(array, seed):
    """Explicit list indexing. No multiplicity matrix or matrix product."""
    nw, nj, p = array.shape
    w, j = picks(nw, 250511), picks(nj, seed)
    result = np.empty((3, 50_000, p), dtype=np.int64)
    wtot, jtot = array.sum(axis=1), array.sum(axis=0)
    for start in range(0, 50_000, 100):
        take = slice(start, start + 100)
        result[0, take] = wtot[w[take]].sum(axis=1)
        result[1, take] = jtot[j[take]].sum(axis=1)
        means = array[w[take]].sum(axis=1)
        result[2, take] = means[np.arange(100)[:, None], j[take]].sum(axis=1)
    return result


def confirm(aggregate, figures, name, expected):
    n, j, seed = LAYOUT[name]
    require(figures["name"] == name and figures["pairs"] == n and figures["venues"] == j)
    require(figures["writers"] == 12 and len(figures["rows"]) == 32 and aggregate["columns"] == list(TESTS))
    all_cells = np.asarray(aggregate["primary"], dtype=np.int64)
    reduced = np.asarray(aggregate["sensitivity"], dtype=np.int64)
    require(all_cells.shape == (12, j, 32) and reduced.shape == (12, figures["retained_venues"], 32))
    require(1 < reduced.shape[1] <= j and reduced.shape[1] <= figures["retained_pairs"] <= n)
    unit = aggregate["primary_unit"]
    denominator = unit * j * 12
    alt = aggregate["sensitivity_unit"] * reduced.shape[1] * 12
    for a, d in ((all_cells, denominator), (reduced, alt)):
        require(0 < 4 * d < 2 ** 62 and int(abs(a).max()) * a.shape[1] * 12 <= 4 * d)
    draws = sample(all_cells, seed)
    require(set(expected) == set(KEYS))
    for label, values in zip(KEYS, draws, strict=True):
        require(sha256(values.astype("<i8").tobytes()).hexdigest() == expected[label])
    ordered = np.sort(draws, axis=1)
    groups = dict.fromkeys(SECTIONS, True)
    for k, (title, item) in enumerate(zip(TESTS, figures["rows"], strict=True)):
        section = SECTIONS[int(k >= 6) + int(k >= 12) + int(k >= 20)]
        require((item["test"], item["group"]) == (title, section))
        col = all_cells[:, :, k]
        total = int(col.sum())
        overlap = int(reduced[:, :, k].sum())
        require(item["point_numerator"] == total and item["point_denominator"] == denominator)
        require(item["sensitivity"] == overlap / alt and item["estimate"] == total / denominator)
        require(item["zero_or_sign_change"] is (total * overlap <= 0))
        large = total * 200 >= denominator if k in (0, 6, 7, 20) else total > 0
        require(large is item["sufficient_magnitude"])
        success = large and overlap > 0
        for axis, group in enumerate(("writer", "journal")):
            results = [int(np.delete(col, i, axis=axis).sum()) for i in range(col.shape[axis])]
            scale = denominator - denominator // len(results)
            lo, hi = min(results), max(results)
            require(item["drop_" + group] == dict(low=lo / scale, high=hi / scale, positive=lo > 0))
            success = success and lo > 0
            units = col.sum(axis=1 - axis)
            require(item["directions"][group + "s"] == dict(
                positive=int((units > 0).sum()), negative=int((units < 0).sum()), zero=int((units == 0).sum())))
        require(sum(item["directions"]["pairs"].values()) == 12 * n)
        for dataset, label in zip(ordered, KEYS, strict=True):
            low, ci0, ci1 = [int(dataset[d, k]) for d in (39, 1250, 48749)]
            require(item[label] == dict(familywise_lower=low / denominator, lower95=ci0 / denominator,
                                        upper95=ci1 / denominator, positive_bound=low > 0))
            success = success and low > 0
        require(item["qualifies"] is success)
        groups[section] &= success
    return groups


def check(table, data, draws):
    panels = data["assessments"]
    require(set(table) == set(panels) == set(draws) == set(LAYOUT))
    require(data["draws"] == 50_000 and data["percentiles"] == [39, 1250, 48749] and data["unit"] == 384)
    both = [confirm(table[key], panels[key], key, draws[key]) for key in LAYOUT]
    claims = {label: all(panel[label] for panel in both) for label in SECTIONS}
    claims["persistence"] &= claims["history"] and claims["succession"]
    claims["all"] = all(claims.values())
    require(claims == data["judgments"])
    return claims


def run(argv):
    require(len(argv) == 1)
    seal = document("results.lock", argv[0])
    data = document("outcomes.json", seal["public"]["outcomes.json"])
    table = document("crossed_cells.json", seal["public"]["crossed_cells.json"])
    print("Two assessments, 64 contrasts, all three types of draws", check(table, data, seal["arrays"]))


if __name__ == "__main__":
    run(sys.argv[1:])
