"""Recover the constituent studies of each assessment with equal journal weights."""
from collections import Counter, defaultdict
from fractions import Fraction
import sys

import analysis_tables as t
import article_bounds as b
from verify_usage import ARMS, ROOT, artifact, check, digest, encode, valid

EXPECTED = {"same": {"ProGene": 21, "DrugProt": 87}, "other": {"Genia": 118}}
CURVES = ("S", "F", "Z", "L", "N", "D")
COHORTS = ("primary", "sensitivity")


def layout(records):
    """The public row order follows the same sorted anonymous journals as the crossed cells."""
    out = {}
    for panel in t.PANELS:
        articles = [(v, src, hit) for group, v, src, hit in records if group == panel]
        by_journal = defaultdict(list)
        for journal, source, overlap in articles:
            check(type(journal) is int and type(overlap) is bool)
            by_journal[journal].append((source, overlap))
        out[panel] = []
        for k in sorted(by_journal):
            sample = by_journal[k]
            code = sample[0][0]
            check(all(name == code for name, _ in sample))
            out[panel].append([code, len(sample), sum(not hit for _, hit in sample)])
    verify(out)
    return out


def verify(book):
    check(set(book) == set(t.PANELS))
    for panel, journals in book.items():
        check(len(journals) == t.VENUES[panel])
        check(sum(n - m for _, n, m in journals) == {"same": 15, "other": 5}[panel])
        total = Counter()
        for study, full, retained in journals:
            check(type(full) is type(retained) is int and 1 <= full <= 8 and 0 <= retained <= full)
            total[study] += full
        check(dict(total) == EXPECTED[panel])


def parts(book, panel, variant):
    live = [(code, row[variant]) for code, *row in book[panel] if row[variant]]
    for source in EXPECTED[panel]:
        keep = [j for j, (code, _) in enumerate(live) if code == source]
        yield source, keep, sum(live[j][1] for j in keep)


def split(book, cells, outcomes):
    """Compute 32 point contrasts. A source that loses every case receives no estimate."""
    verify(book)
    for panel in t.PANELS:
        matrix = cells[panel]
        check(tuple(matrix["columns"]) == b.TITLES)
        pooled = outcomes["assessments"][panel]
        for variant, cohort in enumerate(COHORTS):
            blocks = matrix[cohort]
            scale = matrix[cohort + "_unit"]
            groups = list(parts(book, panel, variant))
            m = sum(len(cols) for _, cols, _ in groups)
            check(m == pooled["retained_venues" if variant else "venues"])
            check(len(blocks) == 12 and all(len(line) == m for line in blocks))
            for col, row in enumerate(pooled["rows"]):
                check(row["test"] == b.TITLES[col])
                total = 0
                for source, group, pairs in groups:
                    num = sum(writer[j][col] for writer in blocks for j in group)
                    den = 12 * len(group) * scale
                    total += num
                    yield [panel, cohort, source, len(group), pairs, row["test"], num, den, num / den if den else None]
                check(total / (12 * m * scale) == row["sensitivity" if variant else "estimate"])


def paths(case, mask):
    route = b.selections(case)
    hits = {}
    for key in ("S", "F", "Z", "N", "D"):
        for arm, name in enumerate(ARMS):
            for g in range(6):
                row = route[key, arm, g]
                check(len(row) in (1, 12))
                hits[key, name, g] = (12 // len(row)) * sum((x & mask).bit_count() for x in row)
    for arm in ARMS:
        for g in range(6):
            hits["L", arm, g] = hits["F", arm, g] - hits["Z", arm, g]
    return hits


def trajectories(book, groups, ids, data, labels, averages):
    by_case = defaultdict(Counter)
    seen = Counter()
    for key, case in data:
        by_case[key].update(paths(case, labels[key]))
        seen[key] += 1
    check(seen == dict.fromkeys(ids, 12))
    for panel in t.PANELS:
        for variant, name in enumerate(COHORTS):
            totals = defaultdict(Counter)
            sizes = Counter()
            for key in ids:
                role, journal, _, omit = groups[key]
                if role == panel and not (variant and omit):
                    sizes[journal] += 1
                    totals[journal].update(by_case[key])
            order = sorted(sizes)
            targets = t.scores(averages["panels"][panel], variant)
            for arm in ARMS:
                for metric in CURVES:
                    pooled = [Fraction() for _ in range(6)]
                    for src, columns, pairs in parts(book, panel, variant):
                        series = []
                        for g in range(6):
                            unit = 16 * 12 * 12
                            value = sum((Fraction(totals[order[k]][metric, arm, g], unit * sizes[order[k]])
                                         for k in columns), Fraction())
                            pooled[g] += value
                            series.append(float(value / len(columns)) if columns else None)
                        yield [panel, name, src, len(columns), pairs, arm, metric, *series]
                    for g in range(6):
                        check(float(pooled[g] / len(order)) == targets[metric, arm, g])


def documents(final):
    lock = artifact("results.lock", final)
    target = artifact("target.lock", lock["targets"])
    prior = artifact("review.lock", target["prior"])
    check(prior["routes"] == lock["decisions"])
    names = ("crossed_cells.json", "outcomes.json", "trajectories.json")
    return (target["prior"], *(artifact(k, lock["public"][k]) for k in names))


def contrast_file(book, cells, outcomes):
    rows = list(split(book, cells, outcomes))
    check(len(rows) == 192)
    header = "panel sample source journals pairs comparison numerator denominator difference"
    return {"source_contrasts.csv": t.csv_bytes(header, rows)}


def mapping(book, create):
    path = ROOT / "source_groups.json"
    check(path.resolve() == path and not path.is_symlink())
    if create:
        with path.open("xb") as stream:
            stream.write(encode(book))
    check(path.read_bytes() == encode(book))
    print(path.name, sum(map(len, book.values())), "journal groups", digest(encode(book)))


def run(args):
    check(len(args) == 2 and valid(args[1]))
    mode, key = args
    check(mode in ("--record-scope", "--check-scope", "--record", "--check"))
    create = mode.startswith("--record")
    if mode == "--record-scope":
        check(all(not (ROOT / k).exists() for k in ("target.lock", "results.lock", "outcomes.json")))
    if mode.endswith("-scope"):
        book = layout(b.materials(key)[0])
        mapping(book, create)
        return
    import list_changes
    review, cells, outcome, means = documents(key)
    groups, ids, seals, _ = b.materials(review)
    book = layout(groups)
    mapping(book, False)
    anchor, (labels, _) = list_changes.labels(key)
    check(anchor == review)
    rows = list(trajectories(book, groups, ids, b.records(ids, seals), labels, means))
    check(len(rows) == 108)
    files = contrast_file(book, cells, outcome)
    header = "panel sample source journals pairs arm metric G0 G1 G2 G3 G4 G5"
    files["source_means.csv"] = t.csv_bytes(header, rows)
    t.deliver(files, create)


if __name__ == "__main__":
    run(sys.argv[1:])
