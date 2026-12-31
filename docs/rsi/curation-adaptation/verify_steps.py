"""Reconstruct the signed revision accounting from the public tables only."""
import csv
from fractions import Fraction
import sys

from analysis_tables import agree, scores
from verify_usage import ARMS, ROOT, artifact, check, valid

KEY = "panel arm revision metric component".split()
PARTS = {
    "N": {"keep", "install", "return"},
    "D": {"latest"},
    "offer": {"current"},
    "gap": {"installed_vs_draft"},
}
for mode in ("S", "F", "Z"):
    PARTS[mode] = {"first_turn", "together", "rejoined", "separate"}


def table(name, n):
    path = ROOT / (name + ".csv")
    check(path.resolve() == path and path.is_file())
    with path.open(encoding="utf-8", newline="") as source:
        data = list(csv.DictReader(source))
    check(len(data) == n)
    return data


def ceiling(rows, expected):
    """The same label vector applies across all twelve writers for each article."""
    index = {(r["panel"], r["test"], r["sample"]): r for r in rows}
    check(len(rows) == len(index) == 128)
    for panel, body in expected.items():
        for value in body["rows"]:
            for sample, column in (("full", "estimate"), ("author_screen", "sensitivity")):
                row = index[panel, value["test"], sample]
                bound = Fraction(int(row["numerator"]), int(row["denominator"]))
                check(float(bound) == float(row["shared_labels"]))
                check(0 <= bound and float(bound) <= float(row["within_writer"]) <= float(row["pairwise"]))
                check(abs(value[column]) <= float(bound) + 1e-14)
                minimum = sample == "full" and value["test"] in {"S_change", "F_change", "L_change", "N_vs_static"}
                require_flag = bound < Fraction(1, 200) if minimum else bound == 0
                check(row["minimum_005"] == str(minimum) and row["excluded"] == str(require_flag))
                if require_flag:
                    check(not value["qualifies"])


def change(scope, effects, populations, curves):
    def unique(rows):
        entries = {tuple(row[k] for k in KEY): row for row in rows}
        check(len(entries) == len(rows) == 540)
        return entries

    a, b = unique(scope), unique(effects)
    check(a.keys() == b.keys())
    seen, reported = set(), {}
    for panel, size in populations.items():
        values = curves[panel]
        for arm in ARMS:
            for g in range(1, 6):
                changes = {}
                for mode, sections in PARTS.items():
                    subtotal, count = Fraction(), 0
                    for name in sections:
                        index = panel, arm, str(g), mode, name
                        seen.add(index)
                        x, y = a[index], b[index]
                        check(int(x["n"]) == int(y["n"]) >= 0)
                        diff = sum(int(y[k]) for k in ("gained", "lost", "diff_set_same_hits"))
                        check(diff == int(x["different_set"]) <= int(x["different_ranker"]) <= int(x["n"]))
                        check(0 <= diff <= int(x["replaced_positions"]) <= 16 * diff)
                        pos, neg = (int(y[k + "_numerator"]) for k in ("positive", "negative"))
                        den = int(y["denominator"])
                        check(pos >= 0 and neg >= 0 and den > 0)
                        check((pos + neg) / den <= float(x["contribution_limit"]))
                        check((int(y["gained"]) == 0) == (pos == 0))
                        check((int(y["lost"]) == 0) == (neg == 0))
                        effect = Fraction(pos - neg, den)
                        check(float(effect) == float(y["net"]))
                        if name == "first_turn":
                            check(int(x["n"]) == size * 3 and (mode != "S" or diff == 0))
                        else:
                            if name == "keep":
                                check(diff == 0)
                            subtotal += effect
                            count += int(x["n"])
                    check(count == (12 if mode in ("S", "F", "Z") else 1) * size)
                    changes[mode] = subtotal
                changes["L"] = changes["F"] - changes["Z"]
                for mode in ("N", "D", "S", "F", "Z", "L"):
                    agree(float(changes[mode]), values[mode, arm, g] - values[mode, arm, g - 1])
                agree(float(changes["gap"]), values["N", arm, g] - values["D", arm, g])
                if arm == "matched" and g == 3:
                    reported[panel] = {k: round(float(v) * 100, 6) for k, v in changes.items()}
    check(seen == set(a))
    return reported


def run(argv):
    check(len(argv) == 1 and valid(argv[0]))
    files = artifact("results.lock", argv[0])["public"]
    assessments = artifact("outcomes.json", files["outcomes.json"])["assessments"]
    paths = artifact("trajectories.json", files["trajectories.json"])["panels"]
    populations = {k: v["writers"] * v["pairs"] for k, v in assessments.items()}
    check(populations == {"same": 1296, "other": 1416})
    ceiling(table("article_bounds", 128), assessments)
    result = change(table("revision_scope", 540), table("revision_effects", 540),
                    populations, {k: scores(rows) for k, rows in paths.items()})
    print("Verified 128 limits and 540 components. G3 values in percentage points", result)
    print("The gap is N minus D at G3. The offer uses the preceding incumbent as reference.")


if __name__ == "__main__":
    run(sys.argv[1:])
