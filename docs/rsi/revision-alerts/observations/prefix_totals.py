"""Score a sealed set of prefix predictions with the original target labels."""
import csv
import io
import sys

import prefix_forecasts as forecast
from prefix_forecasts import HERE, HEADINGS, SEALED, COUNTS, e, main, totals, protocol
from source import SUBJECTS, encoded, read, require, sha
import routing


COLUMNS = ("field", "month", "history", "n", *HEADINGS)


def location(field):
    require(field in SUBJECTS)
    return HERE/f"{field}_prefix.csv"


def empty():
    return [{h: dict.fromkeys(("n", *HEADINGS), 0) for h in totals.CASES} for _ in totals.PERIODS]


def by_month(rows, observations, cases):
    groups = {field: empty() for field in SUBJECTS}
    for row, y, item in zip(rows, observations, cases, strict=True):
        require(item.field in groups and item.period in totals.PERIODS and e.integer(y, 0, 1))
        table = groups[item.field][item.period]
        for name, forecasts in zip(totals.CASES, row, strict=True):
            series = table[name]
            series["n"] += 1
            for key, p in zip(HEADINGS, forecasts, strict=True):
                require(e.integer(p, 10, 990))
                loss = (p-1000*y)**2
                require(loss == totals.cost.loss(p, y))
                series[key] += loss
    return groups


def render(field, groups, primary):
    require(field in SUBJECTS and len(groups) == len(totals.PERIODS))
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    for t, (month, (original, _)) in enumerate(zip(groups, primary, strict=True)):
        require(set(month) == set(totals.CASES))
        n = original["fixed"]["n"]
        for name in totals.CASES:
            data = month[name]
            require(data["n"] == n == original[name]["n"] and 0 <= n <= 16)
            require(all(e.integer(data[k], n*10**2, n*990**2) for k in HEADINGS))
            writer.writerow(dict(field=field, month=totals.month(t), history=name, **data))
    return output.getvalue().encode("ascii")


def parse(field, raw, primary):
    rows = csv.DictReader(io.StringIO(raw.decode("ascii"), newline=""))
    require(tuple(rows.fieldnames) == COLUMNS)
    matrices = empty()
    for t, month in enumerate(matrices):
        for key in totals.CASES:
            row = next(rows, None)
            require(row and (row["field"], row["month"], row["history"]) == (field, totals.month(t), key))
            month[key] = {k: int(row[k]) for k in ("n", *HEADINGS)}
    require(next(rows, None) is None and render(field, matrices, primary) == raw)
    return matrices


def grade(guard, lock, outcome, width, create):
    if create:
        for path in (COUNTS, *(location(f) for f in SUBJECTS)):
            require(not path.exists() and not path.is_symlink())
    prediction = read(SEALED, routing.digest(lock))
    scores = read(main.SCORED, routing.digest(outcome))
    require(scores["replay"] == prediction["replay"])
    repeat, rows, context = forecast.recreate(guard.root, prediction["replay"], width)
    require(repeat == prediction, "different prefix probabilities")
    proof, binding, cohort, opening = context
    guard.unlock(proof)
    flags = main.flags(cohort, opening, read(guard.root/"targets.local", binding["held_dates"]))
    require(sha(encoded(flags)) == scores["labels"])
    by_subject = by_month(rows, flags, cohort)
    outputs = {}
    for field in SUBJECTS:
        files = [main.paths()[field, name] for name in ("months", "changes")]
        primary = totals.parse(field, *(e.read(p, scores["statistics"][p.name]) for p in files))
        result = render(field, by_subject[field], primary)
        require(parse(field, result, primary) == by_subject[field])
        outputs[location(field)] = result
    for path, raw in outputs.items():
        if create:
            e.put(path, raw)
        require(e.read(path) == raw)
    data = dict(prefix=lock, outcomes=outcome, files={p.name: sha(raw) for p, raw in outputs.items()})
    return protocol.save(COUNTS, data, create)


if __name__ == "__main__":
    mode, width, lock, outcome = sys.argv[1:]
    require(__debug__ and mode in ("--check", "--record") and width in tuple("123456"))
    print("counts", grade(forecast.guard(grade=True), lock, outcome, int(width), mode == "--record"))
