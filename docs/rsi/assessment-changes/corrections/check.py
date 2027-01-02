"""Verify the archived probability movements and the exploratory decomposition."""
import argparse
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import effects
import forecast_sums as source
from measures import BLOCKS, DELTA, GROUPS, MONTHS, PAIRS, STEPS, require

MANIFEST = "f4ee605762cdb4cab9a5381483f661167b3e88a935753c1232676799e07389c3"
COUNTS = {"moves.csv": 3960, "levels.csv": 135, "differences.csv": 81, "uncertainty.csv": 1548}
CODE = {"METHOD.md", "measures.py", "forecast_sums.py", "effects.py", "intervals.py"}
FINAL = "paired.G5"


def material():
    info = source.record(source.HOME/"sources.json", MANIFEST)
    require(set(info["sources"]) == CODE and info["counts"] == COUNTS)
    require(set(info["outputs"]) == set(COUNTS))
    for name, pin in info["sources"].items():
        source.checked(source.HOME/name, pin)
    tables = {k: source.checked(source.HOME/k, v) for k, v in info["outputs"].items()}
    require({k: v.count(b"\n")-1 for k, v in tables.items()} == COUNTS)
    return tables


def intervals(raw):
    expected = set()
    for kind in ("months", "three_months"):
        for x, y in PAIRS:
            for group in GROUPS:
                for label in ("gain", "move_rms", "alignment", "midpoint_gain"):
                    if label != "midpoint_gain" or y == "D":
                        expected.add((kind, "", group, x, y, label))
            for a, b in STEPS:
                for label in DELTA:
                    expected.add((kind, a, b, x, y, label))
    result = {}
    for row in effects.rows(raw):
        key = tuple(row[k] for k in ("sampling", "from_group", "to_group",
                                      "reference", "alternative", "quantity"))
        require(key in expected and key not in result)
        count = int(row["undefined"])
        require(0 <= count <= 50_000)
        low, high = row["lower95"], row["upper95"]
        if count:
            require(key[-1] in ("alignment", *DELTA[1:]) and low == high == "")
            result[key] = None
        else:
            require(-10 <= float(low) <= float(high) <= 10)
            result[key] = float(low), float(high)
    require(expected == set(result))
    return result


def original(scores, changes, bounds):
    """Match earlier points and percentile endpoints at their recorded precision."""
    folder = source.STUDY
    response = source.record(folder/"conditional.lock", source.AVERAGES)
    stats = source.record(folder/"statistics.lock", response["statistics"])

    def read(info, filename):
        return effects.rows(source.checked(folder/filename, info["files"][filename]))

    previous = {r["comparison"]: r for r in read(stats, "estimates.csv")}
    earlier = {(r["contrast"], r["weights"]): r for r in read(response, "response_gains.csv")
               if r["component"] == "observed_advantage"}
    require(len(earlier) == 10)
    seen = []

    def compare(a, b, pair, row):
        if a:
            value = changes[a, b, pair][0]
            key = "gain_change"
        else:
            value = scores[b, pair][2]
            key = "gain"
        limits = bounds["months", a, b, *pair, key]
        require(abs(value-float(row["estimate"])) <= 5.1e-13)
        names = ("lower95", "upper95") if "lower95" in row else ("lower", "upper")
        require(limits is not None and row.get("coverage", "95") == "95")
        require(all(abs(v-float(row[k])) <= 5.1e-10 for k, v in zip(names, limits, strict=True)))
        seen.append((a, b, pair))

    for x, y in PAIRS:
        if x not in ("position", "uniform"):
            label = "A.G5" if x == "C" else f"{y}.vs-{x}"
            compare("", FINAL, (x, y), previous[label])
    references = {}
    for a, b in STEPS:
        arm, g = a.split(".")
        if arm == "swapped":
            continue  # The earlier order analysis is a different contrast at 97.5%.
        name = b.split(".")[1]+"-"+g if arm in ("shared", "paired") else "vs-"+arm
        for label, pair in (("A", ("C", "D")), ("J", ("prefix", "J"))):
            compare(a, b, pair, previous[label+"."+name])
        if b == FINAL:
            references[name] = a
    references["level"] = ""
    for (name, weight), row in earlier.items():
        compare(references[name], FINAL, (weight, "D"), row)
    require(len(seen) == len(set(seen)) == 33)
    return len(seen)


def verify(archive=None, resample=False):
    tables = material()
    if archive is not None:
        regenerated = source.rebuild(archive)
        require(effects.move_table(regenerated) == tables["moves.csv"], "Different archived movements")
    cells, sizes = effects.cell_data(tables["moves.csv"])
    require(len(cells) == len(BLOCKS)*len(GROUPS)*len(MONTHS) and sum(sizes) == 230)
    scores = effects.levels(cells, sizes)
    changes = effects.contrasts(scores)
    for name, raw in effects.estimates(scores, changes).items():
        require(raw == tables[name], "Different point estimate")
    bounds = intervals(tables["uncertainty.csv"])
    count = original(scores, changes, bounds)
    if resample:
        from intervals import recompute
        require(recompute(cells, sizes, scores, changes) == tables["uncertainty.csv"],
                "Different resampling result")
    print(f"Verified {len(cells)*len(PAIRS)} monthly sums against the release digests.")
    print(f"Recomputed {len(scores)} levels and {len(changes)} contrasts. Matched {count} earlier intervals.")
    print("Recomputed all 1,548 interval records." if resample else
          "Checked interval digests and structure. Use --resample to recompute them.")
    print("Reconstructed movements from the three original records." if archive is not None else
          "The public tables do not verify the underlying manuscript records.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Absolute path to an existing private forecast archive")
    parser.add_argument("--resample", action="store_true", help="Run both sets of 50,000 draws with NumPy")
    args = parser.parse_args()
    try:
        verify(args.archive, args.resample)
    except ModuleNotFoundError as exc:
        if exc.name != "numpy":
            raise
        parser.error("Run --resample without -S in an environment with NumPy.")
    except (OSError, ValueError) as exc:
        parser.error(f"Cannot verify the supplied records ({type(exc).__name__}). "
                     "Check the archive path, file contents and line endings.")


if __name__ == "__main__":
    main()
