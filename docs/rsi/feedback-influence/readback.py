"""Verify published one-turn outcomes without importing NumPy or the study programs."""
from collections import Counter, defaultdict
import csv
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]
GROUP = ("headings", "proteomics", "classes")
ARM = ("matched", "rotated", "withheld")
CONTROL = ("tied", "unflagged", "skip", "empty")
ACTION = ("keep", "install", "restore")
VALUE = (332640, 6652800, 5322240)
TITLES = ("blend", "bm25", "character", "cosine", "stem", "ridge")
FIELDS = ("n", "offer", "restore", "previous_offer", "previous_restore", "memory_change",
          "switch", "gain", "loss", "switch_equal", "corrected", "introduced", "best_full",
          "best_alternative", "sum_full", "sum_alternative", "gain_units", "loss_units")
NAMES = ("overall", "by_writer", "by_turn", "previous_errors", "actions")
EXTRA = ((), ("block",), ("turn",), ("delayed", "held"), ("comparison_action", "full_action"))


def check(ok):
    if not ok:
        raise ValueError("one-turn readback mismatch")


def fetch(p, key):
    check(p.is_relative_to(BASE) and p.resolve() == p and p.is_file())
    check(0 < p.stat().st_size < 6_000_000)
    b = p.read_bytes()
    check(sha256(b).hexdigest() == key)
    return b


def manual(expr):
    parts = []
    for token in expr.split():
        term = re.fullmatch(r"(-?[0-9]{1,3})([a-l])([a-l]?)", token)
        check(bool(term))
        w = int(term[1])
        a = ord(term[2])-97
        b = ord(term[3])-97 if term[3] else None
        parts.append((w, a, b))
    check(0 < len(parts) <= 16)

    def rank(query):
        answer, candidates = query
        check(0 <= answer < 12 and len(candidates) == 12)
        values = [sum(w*x[i]*(1_000_000 if j is None else x[j]) for w, i, j in parts)
                  for x in candidates]
        place = 1 + sum(v > values[answer] or (v == values[answer] and k < answer)
                        for k, v in enumerate(values))
        return 27720 // place
    return rank


def lookup(panels):
    @lru_cache(maxsize=1024)
    def scores(g, expr):
        f = manual(expr)
        values = [sum(map(f, q))*(12//len(q)) for q in panels[g]]
        return tuple(values) if g == 0 else (sum(values),) * (10 if g == 1 else 8)
    return scores


def previous(values, choice):
    if choice == 0:
        status = (values[1] > values[0]) + 2*(values[2] > values[0])
        return ("best", "miss_offer", "miss_restore", "miss_both")[status]
    if values[choice] < values[0]:
        return "harm_accept" if choice == 1 else "harm_restore"
    if values[3-choice] > values[choice]:
        return "other_accept" if choice == 1 else "other_restore"
    return "best"


def binding(entries, fixed, authored, scores):
    for row in entries:
        panel, _, journal, arm, generation, turn = row[:6]
        key = (GROUP[panel], ARM[arm], "active" if generation == -1 else str(generation))
        book = authored[arm] if generation == -1 else fixed
        expressions, identity = book
        values = [scores(panel, x)[journal] for x in expressions] + [-1]
        before = [values[x] for x in row[8:11]]
        held = previous(before, row[11])
        late = previous([27720//v if v > 0 else -1 for v in row[12:15]], row[11])
        now = [values[x] for x in row[15:18]]
        a = row[18]
        actual = now[a]
        check(actual >= 0 and (generation != -1 or before[row[11]] == now[0]))
        yield row, key, identity[row[9]] if row[9] >= 0 else None, held, late, now


def compute(records, fixed, families, scores):
    output = [defaultdict(lambda: [0]*18) for _ in NAMES]
    offered = defaultdict(set)
    seen = Counter()
    for block, cases in enumerate(records):
        check(len(cases) == 20340)
        streams = families[block]
        for row, key, earlier, truth, label, now in binding(cases, fixed, streams, scores):
            if earlier is not None:
                offered[key].add(earlier)
            chosen = row[18]
            high = max(now)
            v = now[chosen]
            seen[(block, key[0], key[2] == "active")] += 1
            for j, alternative in enumerate(CONTROL):
                pick = row[19+j]
                delta = v-now[pick]
                other = now[pick]
                check(other >= 0)
                changed = row[23:25] != row[25+2*j:27+2*j]
                check(changed or chosen == pick)
                values = (1, now[1] >= 0, now[2] >= 0, row[13] != 0, row[14] != 0,
                          changed, chosen != pick, delta > 0, delta < 0, not delta and chosen != pick,
                          v == high > other, other == high > v, v == high, other == high, v, other,
                          max(0, delta), max(0, -delta))
                suffix = ((), (str(block),), (str(row[5]),), (label, truth), (ACTION[pick], ACTION[chosen]))
                for table, extra in zip(output, suffix, strict=True):
                    ref = table[(*key, alternative, *extra)]
                    for i in range(18):
                        ref[i] += values[i]
    check(len(seen) == 72 and sum(seen.values()) == 244080)
    for (_, group, live), count in seen.items():
        n = (147, 10, 8)[GROUP.index(group)]
        check(count == n*12*(1 if live else 6 if group == "headings" else 36))
    return output, offered


def verify_tables(tables, offers, read):
    checks = 0
    sizes = (252, 3024, 1008, 16128, 2268)
    for name, keys, observed, expected in zip(NAMES, EXTRA, tables, sizes, strict=True):
        seen = set()
        for row in read(name):
            ident = tuple(row[k] for k in ("panel", "arm", "draft", "comparison", *keys))
            check(ident not in seen and int(row["unit"]) == VALUE[GROUP.index(ident[0])])
            seen.add(ident)
            check([int(row[k]) for k in FIELDS] == observed.get(ident, [0]*18))
            if name == "overall":
                check(int(row["distinct_previous_offers"]) == len(offers.get(ident[:3], set())))
            checks += 1
        check(len(seen) == expected and set(observed) <= seen)
    return checks


def verify_means(tables, read):
    def evaluate(region, key, omit=-1):
        result = []
        for panel in (GROUP[1:] if region == "citation_mean" else (region,)):
            ix = (panel, *key)
            v = list(tables[0][ix])
            if omit != -1:
                for z, x in enumerate(tables[1][(*ix, str(omit))]):
                    v[z] -= x
            unit = VALUE[GROUP.index(panel)]
            result.append(tuple(Fraction(v[k], v[0]*(unit if k > 13 else 1)) for k in (14, 15, 6, 7, 8)))
        avg = tuple(sum(z)/len(z) for z in zip(*result, strict=True))
        return (*avg, avg[0]-avg[1])

    seen = set()
    for row in read("means"):
        group, treatment = row["panel"], row["comparison"]
        arm, draft = row["arm"], row["draft"]
        key = (arm, draft, treatment)
        check((group, key) not in seen)
        seen.add((group, key))
        expected = evaluate(group, key)
        range_ = [evaluate(group, key, i)[-1] for i in range(12)]
        vals = tuple(Fraction(row[k]) for k in
                     ("full", "alternative", "switch", "gain", "loss", "difference", "omit_min", "omit_max"))
        check(vals == (*expected, min(range_), max(range_)))
        shifts = [row[k] for k in ("full_vs_g1", "alternative_vs_g1", "difference_vs_g1")]
        if draft == "active":
            check(not any(shifts))
        else:
            ref = evaluate(group, (arm, "1", treatment))
            check(list(map(Fraction, shifts)) == [expected[k]-ref[k] for k in (0, 1, -1)])
    check(len(seen) == 336)
    return len(seen)


def banks(drafts):
    baseline = [drafts["fixed"][k]["rank"] for k in TITLES]
    check(len(set(baseline)) == 6)
    groups = {j: {} for j in range(12)}
    for d in drafts["series"]:
        block, arm = d["block"], ARM.index(d["arm"])
        check(arm not in groups[block] and len(d["offers"]) == 5)
        ranks, keys = [baseline[0]], [None]
        for obj in d["offers"]:
            ranks.append(obj["rank"] if obj is not None else ranks[-1])
            keys.append(json.dumps(obj, sort_keys=True) if obj is not None else None)
        groups[block][arm] = (ranks, keys)
    check(all(len(t) == 3 for t in groups.values()))
    return (baseline, baseline), groups


def main(key):
    manifest = json.loads(fetch(HERE/"results.lock", key))

    def source(path):
        rel = path.relative_to(BASE).as_posix()
        return json.loads(fetch(path, manifest["inputs"][rel]))

    def rows(kind):
        name = kind + ".csv"
        return csv.DictReader(StringIO(fetch(HERE/name, manifest["files"][name]).decode("ascii")))

    a = HERE.parent/"adaptive-audit"
    b = HERE.parent/"reference-linkage"
    fixed, authors = banks(source(a/"drafts.json"))
    first = [entry["held"] for z in range(4) for entry in source(a/f"questions_endpoint_{z:02d}.json")["rows"]]
    other = source(b/"questions_endpoint.json")
    panels = [first, *([v["held"] for v in other[k]] for k in GROUP[1:])]
    check([len(g) for g in panels] == [147, 20, 16] and all(len(v) == 12 for v in first))
    check(sum(len(q) for group in panels[1:] for q in group) == 109)
    check(all(1 <= len(q) <= 4 for group in panels[1:] for q in group))

    def records():
        for block in range(12):
            obj = source(HERE/f"decisions_{block:02d}.json")
            check(obj["block"] == block and obj["version"] == 1 and obj["panels"] == list(GROUP))
            check(obj["arms"] == list(ARM) and obj["views"] == ["full", *CONTROL])
            check(len(obj["fields"]) == 33 and all(len(x) == 33 for x in obj["rows"]))
            yield obj["rows"]

    results, identities = compute(records(), fixed, authors, lookup(panels))
    n = verify_tables(results, identities, rows)
    q = verify_means(results, rows)
    print("checked 244080 one-step comparisons in five views,", n, "count rows,", q, "means")


if __name__ == "__main__":
    check(len(sys.argv) == 2)
    main(sys.argv[1])
