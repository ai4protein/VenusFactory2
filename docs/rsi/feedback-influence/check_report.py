"""Check the tabulated summaries in RESULTS.md against the three locked releases."""
import csv
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
A = ROOT.parent / "adaptive-audit"
B = ROOT.parent / "reference-linkage"
REPORT = ROOT / "RESULTS.md"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def obj(path):
    return json.loads(path.read_bytes())


def rounded(value):
    value = Fraction(value)
    number = Decimal(value.numerator) / Decimal(value.denominator)
    return f"{number:.6f}".replace("-", "−")


def interval(estimate, low, high):
    return f"{rounded(estimate)} [{rounded(low)}, {rounded(high)}]"


def tables(text):
    result = []
    for part in text.split("\n\n"):
        if not part.startswith("| "):
            continue
        header, separator, *lines = part.splitlines()
        require(separator.startswith("| ---"), "invalid table")
        data = [[v.strip() for v in line.split("|")[1:-1]] for line in lines]
        require(all(len(v) == header.count("|") - 1 for v in data), "row length")
        result.append(data)
    return result


def scores():
    pa = {int(r["generation"]): r for r in rows(A / "trajectories.csv") if r["history"] == "matched"}
    pb = {}
    for r in rows(B / "steps.csv"):
        if (r["topic"], r["arm"], r["offset"]) == ("pooled", "matched", "balanced"):
            pb[int(r["generation"]), r["measure"]] = Fraction(int(r["value_num"]), int(r["value_den"]))
    measures = ("draft", "native", "judge", "benefit")
    return [[f"G{i}", *(rounded(pa[i][name]) for name in measures),
             *(rounded(pb[i, name]) for name in measures)] for i in range(6)]


def changes():
    ar = {r["effect"]: r for r in rows(A / "comparisons.csv")}
    br = obj(B / "estimates.json")
    bt = {r["contrast"]: r for r in br["contrasts"]}
    ah = obj(A / "estimates.json")
    require(ah["draws"] == br["draws"] == 50000 and len(ar) == len(bt) == 34, "contrast counts")
    require(sum(int(x["passes"]) for x in ar.values()) == 12
            and sum(x["passes"] for x in bt.values()) == 1, "passing contrasts")
    require(not any(ah["criteria"].values()) and not any(br["all_in_family"].values()), "family criteria")
    result = []
    for name in ("active_change", "judgment_change", "benefit_change", "active_vs_accept",
                 "active_vs_no_return", "active_vs_rotated", "active_vs_withheld"):
        a, b = ar[name], bt[name]
        _, lo, hi = b["interval_units"]["all"]
        result.append([interval(a["mean"], a["joint_low"], a["joint_high"]),
                       interval(Fraction(*b["estimate"]), Fraction(lo, br["denominator"]),
                                Fraction(hi, br["denominator"]))])
    return result


def errors():
    selected = [r for r in rows(A / "corrections_by_writer.csv")
                if (r["history"], r["condition"], r["from"], r["to"]) == ("matched", "aligned", "1", "5")]
    totals = tuple(sum(int(r[k]) for r in selected)
                   for k in ("n", "earlier_errors", "later_errors", "corrected", "introduced", "persistent"))
    require(totals == (8820, 2440, 2430, 111, 101, 2329), "matched corrections")
    columns = ("keep", "keep_missed", "install", "install_harmed", "restore", "restore_harmed", "below")
    counts = [Counter() for _ in range(6)]
    for r in rows(B / "errors.csv"):
        if r["unit"] == "decision" and r["arm"] == "matched":
            values = {k: int(r[k]) for k in columns}
            counts[int(r["generation"]) - 1].update(values)
            counts[-1].update(values)
    return [[str(entry[k]) for k in columns] for entry in counts]


def feedback():
    counts = Counter()
    for row in rows(ROOT / "overall.csv"):
        if row["comparison"] == "unflagged":
            require(int(row["switch"]) == 0, "explicit flag")
        if (row["arm"], row["draft"], row["comparison"]) == ("matched", "active", "tied"):
            for key in ("n", "switch", "gain", "loss"):
                counts[row["panel"] == "headings", key] += int(row[key])
    require([[counts[h, k] for k in ("n", "switch", "gain", "loss")] for h in (True, False)]
            == [[7056, 246, 27, 53], [864, 75, 41, 29]], "one-step choices")
    lock = obj(ROOT / "results.lock")
    require(lock["decisions"] == 244080 and len(lock["views"]) == 5, "feedback cases")
    means = {(r["panel"], r["draft"]): r["difference"] for r in rows(ROOT / "means.csv")
             if (r["arm"], r["comparison"]) == ("matched", "tied")}
    return [[rounded(means[p, i]) for p in ("headings", "citation_mean")] for i in ("1", "5", "active")]


def budget():
    report = obj(A / "usage.json")
    overall = report["overall"]
    require(overall["statuses"]["valid"] == overall["n"] == 156 and overall["reconnects"] == 624,
            "call accounting")
    require(overall["confirmed_effort"] == overall["confirmed_model"] == 0 and overall["cost_usd"] is None,
            "unconfirmed client information")
    require(overall["totals"]["cached_input_tokens"] == 131840 and
            overall["totals"]["reasoning_output_tokens"] == 2232270, "usage subcounts")
    output = []
    for name in ("shared", "matched", "rotated", "withheld", "overall"):
        r = overall if name == "overall" else report["arms"][name]
        output.append([str(r["n"])] + [f"{r['totals'][key]:,}" for key in
                                      ("input_tokens", "output_tokens", "total_tokens")])
    return output


def verify():
    text = REPORT.read_text(encoding="utf-8")
    actual = tables(text)
    require(len(actual) == 5, "report shape")
    for i, expected in enumerate([scores(), changes(), errors(), feedback(), budget()]):
        observed = [row[1:] if i else row for row in actual[i]]
        require(len(observed) == len(expected), f"table {i+1} size")
        for j, (seen, wanted) in enumerate(zip(observed, expected)):
            require(seen == wanted, f"table {i+1} row {j+1} expected {wanted} got {seen}")
    for link in re.findall(r"\]\(([^)]+)\)", text):
        path = (ROOT / link).resolve()
        require(ROOT.parent.resolve() in path.parents and path.is_file(), f"missing source {link}")
    print("verified all five tables", sha256(REPORT.read_bytes()).hexdigest())


if __name__ == "__main__":
    verify()
