"""Rebuild monthly distances from recorded probabilities, without article outcomes."""
from datetime import date
import hashlib
import json
from pathlib import Path

from measures import CASES, MONTHS, PAIRS, require


HOME = Path(__file__).resolve().parent
STUDY = HOME.parent
ROOT = STUDY.parents[2]
CALENDAR = "7fc8276e4802d5b5297437033cb2a4ef8dcd26ef7fac98bbf8a06530e9267b1a"
HISTORIES = "1f990913daf02192daee47875f6c5ef2af723339d52bcb4d1609b1c893539e36"
AVERAGES = "809401aa80260f65de0dac97f203da36433ceae5484c52aa855fe2aa2f990a66"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def packed(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def checked(path, pin, limit=10_000_000):
    require(path.is_absolute() and path.resolve() == path and path.is_file(), "Missing or indirect input")
    require(0 < path.stat().st_size <= limit)
    value = path.read_bytes()
    require(digest(value) == pin, "Input digest mismatch")
    return value


def record(path, pin):
    return json.loads(checked(path, pin))


def receipts():
    replay = record(STUDY/"replay.lock", HISTORIES)
    original = record(STUDY/"prediction.lock", replay["prediction"])
    observations = record(STUDY/"observations.lock", replay["observations"])
    setup = record(STUDY/"evaluation.lock", observations["evaluation"])
    conditional = record(STUDY/"conditional.lock", AVERAGES)
    means = record(STUDY/"response.lock", conditional["response"])
    column = original["projection"]
    require(original["observations"] == replay["observations"])
    require(means["replay"] == HISTORIES)
    require(means["predictions"] == replay["verified"] == column["sha256"])
    require(means["cases"] == len(CASES) and means["manuscripts"] == 230)
    require(setup["earlier"]["calendar"] == record(STUDY/"source/capacity.json", CALENDAR)["calendar"])
    return setup["earlier"], column, means["averaged"], observations["sample"]["first_months"]


def chronology(entries, partition):
    """Match the earlier date split and the anonymous manuscript order."""
    require(len(entries) == 650)
    require(all(type(v) is int for row in entries for v in row))
    order = [i for i, _, _ in entries]
    require(order == sorted(set(order)) and all(0 <= i <= 3885 for i in order))
    require(all(0 < start <= end <= date.max.toordinal() for _, start, end in entries))
    cutoff = sorted(end for _, _, end in entries)[279]
    days = {end for _, start, end in entries if start <= cutoff < end}
    starts = {i: date.fromordinal(start) for i, start, _ in entries
              if start > cutoff and sum(day < start for day in days) >= 4}
    order = sorted(starts, key=lambda i: digest(packed(["edition33", "ordinal", i])))
    require(len(order) == 230 and digest(packed(order)+b"\n") == partition["groups"]["test"])
    dates = [(starts[i].year, starts[i].month) for i in order]
    levels = sorted(set(dates))
    require(len(levels) == len(MONTHS))
    return [levels.index(pair) for pair in dates]


def probabilities(values, averages, prefix):
    require(type(averages) is list and len(averages) == 4)
    require(all(type(v) is int for v in averages))
    require(averages[:2] == [values["C"], values["D"]])
    require({"C", "D", "J", "M", "H", "E", "N", "F"} <= values.keys())
    require(not ({"position", "uniform", "prefix"} & values.keys()))
    q = dict(values, position=averages[2], uniform=averages[3], prefix=prefix)
    require(all(type(p) is int and 10 <= p <= 990 for p in q.values()))
    return q


def distances(projections, averages, months):
    """One vector per observation month and writing history. No terminal labels."""
    sums = {(m, k): [0]*len(PAIRS) for m in MONTHS for k in CASES}
    for i, (row, response, month) in enumerate(zip(projections, averages, months, strict=True)):
        require(type(row["index"]) is int and row["index"] == i and set(row["programs"]) == set(CASES))
        require(type(month) is int and month in MONTHS)
        for name, avg in zip(CASES, response, strict=True):
            values = row["programs"][name]["forecasts"]
            q = probabilities(values, avg, row["comparison"]["prefix"])
            total = sums[month, name]
            for j, (start, end) in enumerate(PAIRS):
                total[j] += (q[end]-q[start])**2
    return sums


def rebuild(directory):
    require(directory.is_absolute() and directory.resolve() == directory and directory.is_dir())
    require(not directory.is_relative_to(ROOT) and not ROOT.is_relative_to(directory))
    partition, source, average_pin, sizes = receipts()
    calendar = record(directory/"chronology.local", partition["calendar"])
    months = chronology(calendar, partition)
    require([months.count(i) for i in MONTHS] == sizes)
    averages = record(directory/"response.local", average_pin)
    raw = checked(directory/"predictions.local", source["sha256"], limit=source["bytes"])
    require(len(raw) == source["bytes"] and raw.count(b"\n") == 230)
    return distances(map(json.loads, raw.splitlines()), averages, months)
