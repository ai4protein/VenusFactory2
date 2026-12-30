"""Compare released cell scores with the pre-outcome upper limits."""
import csv
import sys

import decision_limits as bounds
import outcome_analysis as analysis
from decision_limits import FLAT, FACTOR, ROOT, a, criteria, flow, need, np, pack, write

REPORT = ROOT/"limits_checked.json"


def load_cells(files, n):
    keys = {item[1:] for term in criteria.design() for item in term.terms}
    columns = {key: np.empty((12, n), dtype=np.int64) for key in keys}
    for b, f in zip(range(12), files, strict=True):
        with f.open(encoding="utf8", newline="") as handle:
            rows = csv.DictReader(handle)
            for h in criteria.GROUPS:
                for g in range(6):
                    target = [(code, mat) for (arm, code, gen), mat in columns.items()
                              if h == arm and g == gen]
                    for j in range(n):
                        row = next(rows)
                        actual = [row[k] for k in ("block", "history", "generation", "journal_slot")]
                        need(actual == list(map(str, (b, h, g, j))))
                        for label, matrix in target:
                            v = int(row[label])
                            need(0 <= v <= criteria.SCALE)
                            matrix[b, j] = v
            need(next(rows, None) is None)
    return np.stack([entry.raw(columns) for entry in criteria.design()])


def ordered(left, right):
    need(all(x <= y for x, y in zip(left, right, strict=True)))


def reconcile(contrast, raw, u, j, claim, estimate, optimistic):
    need(contrast.name == claim["effect"] == estimate["effect"] == optimistic["effect"])
    need(raw.shape == u.shape == (12, len(j)))
    need(estimate["denominator"] == optimistic["denominator"] == raw.size*criteria.SCALE)
    need(int(raw.sum()) == estimate["numerator"])
    need(estimate["omitted_worst"] == [bounds.remnant(raw.sum(axis=d)) for d in (1, 0)])
    if contrast.name == FLAT:
        need(np.array_equal(raw, u) and np.array_equal(raw.sum(axis=0), j))
    else:
        need(np.all(np.abs(raw) <= u) and np.all(np.abs(raw.sum(axis=0)) <= j))
    need(estimate["numerator"] <= claim["journal_total"] == int(j.sum()))
    need(estimate["omitted_worst"][1] <= claim["omit_journal"] == bounds.remnant(j))
    ordered(estimate["omitted_worst"], optimistic["omitted_worst"])
    for group in ("writers", "journals", "joint"):
        ordered(estimate["intervals"][group], optimistic["intervals"][group])
    ordered(estimate["intervals"]["journals"], claim["journal_intervals"])
    need(not estimate["passes"] or claim["permits_pass"])
    positive = sum(1 << i for i, total in enumerate(raw.sum(axis=1)) if total > 0)
    return positive


def compare(limits, scores, cells):
    upper = np.asarray(limits["by_cell"], dtype=np.int64)*FACTOR
    journal = np.asarray(limits["by_journal"], dtype=np.int64)*FACTOR
    need(upper.shape == cells.shape == (34, 12, limits["journals"]))
    need(journal.shape == (34, limits["journals"]))
    missing = bounds.missed_writers()
    results = []
    all_records = zip(criteria.design(), cells, upper, journal, limits["summary"],
                      scores["effects"], limits["optimistic"]["effects"], strict=True)
    for term, raw, u, j, claim, actual, top in all_records:
        good = reconcile(term, raw, u, j, claim, actual, top)
        missed = int(missing[good])
        need(missed < 74 or actual["intervals"]["writers"][-1] <= 0)
        if actual["passes"]:
            reason = "passed"
        elif term.name == FLAT:
            reason = "observed_audit_condition"
        elif not claim["permits_pass"]:
            reason = "cannot_pass_given_choices"
        elif actual["numerator"] < 0:
            reason = "negative_mean"
        elif actual["numerator"] == 0:
            reason = "zero_mean"
        elif not actual["magnitude"]:
            reason = "below_required_size"
        else:
            need(not actual["directional"])
            reason = "directional_criteria"
        results.append(dict(effect=term.name, group=term.group, status=reason,
                            positive_writers=good.bit_count(), missing_draws=missed,
                            positive_cells=int(np.sum(raw > 0)), negative_cells=int(np.sum(raw < 0)),
                            zero_cells=int(np.sum(raw == 0)),
                            zero_when_change_possible=int(np.sum((raw == 0) & (u > 0)))))
    return results


def run(args):
    need(len(args) == 3 and args[0] in ("--write", "--verify"))
    need(all(a.hexadecimal(k) for k in args[1:]))
    create = args[0] == "--write"
    allowed = [bounds.FILE, *bounds.CODE, a.VERIFIED, a.OPEN, a.FINAL, *analysis.OUTPUTS]
    if create:
        a.clear([REPORT])
    else:
        allowed.append(REPORT)
    prohibited = tuple(a.phases("endpoint"))
    sys.addaudithook(a.guard(allowed, [REPORT] if create else ()))
    flow.examine((a.SHARDS/"questions_endpoint_00.json", flow.log.LOG, *prohibited))
    early = a.read(bounds.FILE, args[1])
    final = a.read(a.FINAL, args[2])
    need(early["code"] == a.fixed(bounds.CODE))
    need(early["verified"] == a.fp(a.VERIFIED) == a.read(a.OPEN, final["endpoint"])["previous"])
    need(early["journals"] == final["journals"] and early["blocks"] == final["blocks"] == 12)
    need(early["scale"] == 60 and final["files"] == {f.name: a.fp(f) for f in analysis.OUTPUTS})
    stats = a.read(ROOT/"estimates.json")
    data = load_cells(analysis.CELLS, final["journals"])
    audit = compare(early, stats, data)
    result = dict(limits=args[1], effects=args[2], values=int(data.size), comparisons=audit)
    if create:
        write(REPORT, result)
    need(REPORT.read_bytes() == pack(result))
    print(args[0], len(audit), int(data.size), a.fp(REPORT))


if __name__ == "__main__":
    run(sys.argv[1:])
