"""Check why an audit was uninformative and what earlier questions add at a fixed turn."""

from collections import Counter, defaultdict
import csv
from fractions import Fraction
from hashlib import sha256
import sys

import decision_audit as d
import external_recount as r
from evidence_tables import export, value

CAUSES = ("all_methods", "same_results", "offsets", "rounding")
CHECK = r.check


def method_status(matrix, turn):
    ranks = {m[turn-1] for m in matrix}
    return Counter(anchors=1, uniform=int(len(ranks) == 1), perfect=int(ranks == {10**6}))


def flat_reason(matrix, plans, turn):
    """Condition on a flat audit with a loss, which implies differing decisions."""
    CHECK(2 <= len(plans) <= 3)
    if method_status(matrix, turn)["uniform"]:
        return "all_methods"
    lines = {tuple(matrix[i][turn-1] for i in plan) for plan in plans}
    if len(lines) == 1:
        return "same_results"
    return "offsets" if len({sum(row) for row in lines}) == 1 else "rounding"


def pool(sheets, indices, start, stop):
    CHECK(1 <= start <= stop <= 4)
    totals = {name: sum(sum(z) for z in sheets[i][start-1:stop]) for name, i in indices.items()}
    return {k: round(Fraction(v - totals["keep"], 4*(stop-start+1))) for k, v in totals.items()}


def counts(matrix, plans, sheets, scores, entry, g):
    visible, terminal, chosen = d.compare(sheets, g, entry, scores)
    candidates = dict(zip(r.ACTIONS, (entry[0], g, entry[1]), strict=True))
    legal = {s: i for s, i in candidates.items() if s in terminal}
    CHECK(visible == pool(sheets, legal, g, g))
    pooled = pool(sheets, legal, 1, g)
    current = max(visible, key=visible.get)
    earlier = max(pooled, key=pooled.get)
    if g == 1:
        CHECK(pooled == visible and current == earlier)
    available = len(legal) > 1
    single_tie, pool_tie = available and not any(visible.values()), available and not any(pooled.values())
    highest = max(terminal.values())
    error = highest - terminal[chosen]
    result = Counter(cells=1, legal=int(available), single_flat=int(single_tie), prefix_flat=int(pool_tie),
                     resolved=int(single_tie and not pool_tie), lost_signal=int(pool_tie and not single_tie),
                     errors_flat=int(single_tie and error > 0), flat_loss=error if single_tie else 0,
                     less_than_best=highest-terminal[earlier], best=highest, prefix=terminal[earlier],
                     single=terminal[current], native=terminal[chosen])
    if single_tie and error > 0:
        reason = flat_reason(matrix, [plans[i] for i in legal.values()], g)
        result[reason], result[reason+"_loss"] = 1, error
    for name, other in (("native", chosen), ("single", current)):
        delta = terminal[earlier] - terminal[other]
        result["changed_"+name] = int(earlier != other)
        result["wins_"+name] = int(delta > 0)
        result["losses_"+name] = int(delta < 0)
        result["equal_"+name] = int(delta == 0)
        result["difference_"+name] = delta
    return result


def validate_total(x):
    CHECK(x["cells"] == r.N)
    CHECK(x["legal"] >= max(x["single_flat"], x["prefix_flat"]))
    CHECK(x["prefix_flat"] == x["single_flat"] - x["resolved"] + x["lost_signal"])
    CHECK(x["errors_flat"] == sum(x[k] for k in CAUSES))
    CHECK(x["flat_loss"] == sum(x[k+"_loss"] for k in CAUSES))
    CHECK(x["prefix"] + x["less_than_best"] == x["best"])
    for k in ("native", "single"):
        ne = x["wins_"+k] + x["losses_"+k]
        CHECK(ne + x["equal_"+k] == r.N and ne <= x["changed_"+k] <= x["legal"])
        CHECK(x["prefix"] - x[k] == x["difference_"+k])


def summarize(arm, g, observations, stats, blocks, journals):
    validate_total(stats)
    row = dict(arm=arm, generation=g, **observations)
    for k in ("cells", "legal", "single_flat", "prefix_flat", "resolved", "lost_signal", "errors_flat", *CAUSES):
        row[k] = stats[k]
    for k in ("flat_loss", *(k+"_loss" for k in CAUSES), "native", "single", "prefix", "less_than_best"):
        row[k] = value(stats[k])
    for other in ("native", "single"):
        for name in ("changed", "wins", "losses", "equal"):
            k = name+"_"+other
            row[k] = stats[k]
        k = "difference_"+other
        row[k] = value(stats[k])
        for side, seq in (("blocks", blocks), ("journals", journals)):
            CHECK(sum(x[k] for x in seq) == stats[k])
            row[side+"_positive_"+other] = sum(x[k] > 0 for x in seq)
            row[side+"_negative_"+other] = sum(x[k] < 0 for x in seq)
    return row


def summary(key):
    chain = r.lineage(key)
    files = chain["verified.lock"]["files"] | chain["results.lock"]["files"]
    packet = r.read("numeric.json", chain["support.lock"]["numeric"])
    audits = {j: a[2] for j, a, _ in packet["observations"] if j in r.JOURNALS and len(a) == 3}
    CHECK(list(audits) == list(r.JOURNALS) and packet["last"] is None)
    menu = r.read("menus.jsonl", files["menus.jsonl"])
    CHECK([p["unit"] for p in menu] == list(r.JOURNALS))
    observations, total, blocks, journals = (defaultdict(Counter) for _ in range(4))
    histogram = Counter()
    for mat in audits.values():
        known = 0
        for g in range(1, 5):
            s = method_status(mat, g)
            observations[g].update(s)
            known += 1 - s["uniform"]
        histogram[known] += 1
    for b in r.BLOCKS:
        f, h = f"choices_{b}.jsonl", f"utilities_{b}.jsonl"
        for p, votes, paid in zip(menu, r.read(f, files[f]), r.read(h, files[h]), strict=True):
            j = p["unit"]
            CHECK(j == votes["unit"] == paid["unit"] and b == votes["block"] == paid["block"])
            for arm in r.ARMS:
                x = votes["arms"][arm]
                y = paid["arms"][arm]
                plans = [d.select(p["primary"], word) for word in x["choices"]["adapted"]]
                sheets = [d.audit_sheet(a, audits[j]) for a in plans]
                scores = y["scores"]["adapted"]
                path = x["paths"]["active"]
                CHECK(r.trace(path, scores)[0] == y["paths"]["active"])
                for g, entry in enumerate(path, 1):
                    a = counts(audits[j], plans, sheets, scores, entry, g)
                    total[arm, g].update(a)
                    blocks[arm, g, b].update(a)
                    journals[arm, g, j].update(a)
    rows = []
    for arm in r.ARMS:
        for g in range(1, 5):
            row = summarize(arm, g, observations[g], total[arm, g],
                            [blocks[arm, g, b] for b in r.BLOCKS], [journals[arm, g, j] for j in r.JOURNALS])
            rows.append(row)
    return rows, [dict(discriminating_questions=g, journals=histogram[g]) for g in range(5)]


def crosscheck(rows):
    with (r.HERE/"authority.csv").open(encoding="utf8", newline="") as f:
        points = [x for x in csv.DictReader(f) if x["judge"] == "all"]
    for x, y in zip(rows, points, strict=True):
        CHECK(x["arm"] == y["arm"] and x["generation"] == int(y["generation"]))
        CHECK(x["legal"] == int(y["alternatives"]) and x["errors_flat"] == int(y["mistake_flat"]))
        CHECK(x["single_flat"] + x["cells"] - x["legal"] == int(y["flat_audit"]))
        CHECK(x["flat_loss"] == y["gap_flat"])
        delta = Fraction(x["difference_single"]) - Fraction(x["difference_native"])
        CHECK(abs(delta - Fraction(y["native_minus_audit"])) <= Fraction(1, 10**10))


def run(argv):
    CHECK(len(argv) == 2 and argv[0] in ("--verify", "--write"), "mode and results digest required")
    rows, hist = summary(argv[1])
    crosscheck(rows)
    for name, items in (("resolution.csv", rows), ("questions.csv", hist)):
        path = r.HERE/name
        data = export(items)
        if argv[0] == "--write":
            with path.open("xb") as f:
                f.write(data)
        CHECK(path.resolve() == path and not path.is_symlink() and path.read_bytes() == data, name)
        print(name, len(items), sha256(data).hexdigest())


if __name__ == "__main__":
    run(sys.argv[1:])
