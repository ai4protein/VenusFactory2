"""Cross-check the published accounting using CSV files and the standard library."""
import csv
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
import io
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
ARMS = ("matched", "rotated", "withheld")
SCORES = {"aligned": "judge", "empty": "judge_empty", "shift": "judge_shift"}
PAIRS = [(i, i+1) for i in range(5)] + [(1, 5)]
STATES = ("best", "miss_both", "miss_offer", "miss_restore", "harm_accept",
          "harm_restore", "other_accept", "other_restore")
UNIT = 12 * 27720  # integer units per decision
EDGES = ("corrected", "introduced", "persistent", "retained_best")


def check(value, label):
    if not value:
        raise ValueError(label)


def checked(name, pin):
    path = ROOT / name
    check(path.parent == ROOT and path.resolve() == path, "invalid path")
    data = path.read_bytes()
    check(sha256(data).hexdigest() == pin, "checksum: " + name)
    return data.decode("utf-8")


def records(name, manifest, keys):
    files = manifest["files"]
    pin = files.get(name, files.get("docs/rsi/adaptive-audit/" + name))
    rows = csv.DictReader(io.StringIO(checked(name, pin)))
    check(rows.fieldnames and len(set(rows.fieldnames)) == len(rows.fieldnames), name)
    seen = set()
    for row in rows:
        check(None not in row and None not in row.values(), name)
        key = tuple(row[k] for k in keys.split())
        check(key not in seen, "duplicate: " + name)
        seen.add(key)
        yield row


def state_counts(rows):
    counts = Counter()
    old, new = Counter(), Counter()
    for r in rows:
        x, y = r["earlier"], r["later"]
        n, before, after = map(int, (r["n"], r["earlier_shortfall"], r["later_shortfall"]))
        check(x in STATES and y in STATES and n >= 0, "state")
        for state, gap in ((x, before), (y, after)):
            check(0 <= gap <= n*UNIT and (gap == 0) == (n == 0 or state == "best"), "gap")
        old[x] += n
        new[y] += n
        if x == "best":
            counts["retained_best" if y == "best" else "introduced"] += n
        else:
            counts["corrected" if y == "best" else "persistent"] += n
        counts["earlier_shortfall"] += before
        counts["later_shortfall"] += after
    check(len(rows) == 64, "incomplete transition matrix")
    return counts, old, new


def reconcile(state, gap, report):
    expected = dict(below=sum(state.values()) - state["best"], loss_total=gap,
                    keep_missed=sum(state[k] for k in STATES[1:4]))
    for action, field in (("accept", "install"), ("restore", "restore")):
        harm = state["harm_" + action]
        expected[field + "_harmed"] = harm
        expected[field + "_suboptimal"] = harm + state["other_" + action]
    check(all(int(report[k]) == v for k, v in expected.items()), "state totals")


def rate(n, denominator):
    return round(n/denominator, 9) if denominator else None


def pair_table(rows, writers, choices, scores, n):
    matrices = defaultdict(list)
    grouped = defaultdict(dict)
    def identify(r):
        return r["history"], r["condition"], int(r["from"]), int(r["to"])
    for r in rows:
        matrices[identify(r)].append(r)
    for r in writers:
        blocks = grouped[identify(r)]
        block = int(r["block"])
        check(block not in blocks, "repeated block")
        blocks[block] = r
    domain = {(h, c, i, j) for h, c, (i, j) in product(ARMS, SCORES, PAIRS)}
    check(set(matrices) == set(grouped) == domain, "pair grid")
    totals, margins, initial = {}, {}, {}
    for key in sorted(domain):
        h, c, i, j = key
        tab, old, new = state_counts(matrices[key])
        check(set(grouped[key]) == set(range(12)), "writer grid")
        for g, state, gap in ((i, old, tab["earlier_shortfall"]), (j, new, tab["later_shortfall"])):
            check(margins.setdefault((h, c, g), (state, gap)) == (state, gap), "adjacent margins")
            if g == 1:
                check(initial.setdefault(c, (state, gap)) == (state, gap), "different G1")
            if c == "aligned":
                reconcile(state, gap, choices[h, "judge", g])
        total = Counter()
        for b, w in grouped[key].items():
            v = {field: int(w[field]) for field in (*EDGES, "gain")}
            check(all(v[k] >= 0 for k in EDGES), "negative state count")
            check(sum(v[k] for k in EDGES) == int(w["n"]) == n*5, "writer choices")
            check(int(w["earlier_errors"]) == v["corrected"]+v["persistent"], "old errors")
            check(int(w["later_errors"]) == v["introduced"]+v["persistent"], "new errors")
            delta = scores[h, j, b][SCORES[c]] - scores[h, i, b][SCORES[c]]
            check(v["gain"] == delta, "writer utility")
            total.update(v)
        check(all(tab[k] == total[k] for k in EDGES), "flow totals")
        check(total["gain"] == tab["earlier_shortfall"]-tab["later_shortfall"], "utility")
        old_errors = total["corrected"] + total["persistent"]
        old_best = total["introduced"] + total["retained_best"]
        totals[key] = dict(**{k: total[k] for k in EDGES}, old_errors=old_errors, old_best=old_best,
                           correction_rate=rate(total["corrected"], old_errors),
                           new_error_rate=rate(total["introduced"], old_best),
                           change=rate(total["gain"], 12*n*5*UNIT))
    return totals


def cell_scores(effect, journals):
    scores = defaultdict(Counter)
    columns = ("draft", "judge", "judge_shift", "judge_empty", "native")
    for b in range(12):
        seen = set()
        for row in records(f"cell_{b:02d}.csv", effect, "history generation journal_slot"):
            h, g, j = row["history"], int(row["generation"]), int(row["journal_slot"])
            check(int(row["block"]) == b and h in ARMS and 0 <= g < 6 and 0 <= j < journals,
                  "cell identifier")
            check((h, g, j) not in seen, "repeated cell")
            seen.add((h, g, j))
            data = {name: int(row[name]) for name in columns}
            check(all(5*UNIT//12 <= x <= 5*UNIT for x in data.values()), "rank outside task")
            scores[h, g, b].update(data)
        check(len(seen) == 18*journals, "incomplete cells")
    for g in (0, 1):
        for b in range(12):
            check(all(scores[h, g, b] == scores["matched", g, b] for h in ARMS), "start")
    for file, keys in (("writer_trajectories.csv", "writer_block"), ("trajectories.csv", "")):
        missing = set(product(ARMS, range(6), range(12) if keys else [None]))
        for row in records(file, effect, "history generation " + keys):
            h, g = row["history"], int(row["generation"])
            b = int(row[keys]) if keys else None
            check((h, g, b) in missing and int(row["journals"]) == journals, file)
            missing.remove((h, g, b))
            members = [b] if keys else range(12)
            if not keys:
                check(row["writers"] == "12", "writer count")
            for k in columns:
                total = sum(scores[h, g, i][k] for i in members)
                check(f"{total/(5*UNIT*journals*len(members)):.9f}" == row[k], file + ": " + k)
        check(not missing, "incomplete trajectory")
    return scores


def choice_table(rows, by_age, scores, journals):
    out = {}
    for r in rows:
        h, setting, g = r["history"], r["setting"], int(r["generation"])
        raw = {k: int(v) for k, v in r.items() if k not in ("history", "setting", "generation")}
        n = 12*journals*(5 if setting == "judge" else 1)
        check(min(raw.values()) >= 0 and raw["decisions"] == n, "opportunity denominator")
        for keys in (("keep", "install", "restore"), ("offers", "invalid", "duplicate")):
            check(sum(raw[k] for k in keys) == n, "opportunity totals")
        for keys in (("keep_missed", "install_suboptimal", "restore_suboptimal"),
                     ("flat_errors", "disjoint_errors", "tie_errors", "departures")):
            check(sum(raw[k] for k in keys) == raw["below"], "error totals")
        if setting == "native":
            change = sum(scores[h, g, b]["native"]-scores[h, g-1, b]["native"] for b in range(12))
            check(change == 5*(raw["gain_total"]-raw["harm_total"]), "succession change")
        key = (h, setting, g)
        check(key not in out, "duplicate opportunity")
        out[key] = raw
    check(set(out) == {(h, s, g) for h in ARMS for s in ("native", "judge")
                       for g in range(int(s == "native"), 6)}, "opportunity grid")
    groups = defaultdict(Counter)
    for r in by_age:
        h, g = r["history"], int(r["generation"])
        check(0 <= int(r["incumbent"]) < g, "controller timing")
        values = {k: int(r[k]) for k in out[h, "native", g]}
        check(min(values.values()) >= 0, "age count")
        groups[h, g].update(values)
    for h, g in product(ARMS, range(1, 6)):
        check(dict(groups[h, g]) == out[h, "native", g], "controller totals")
    return out


def check_flags(rows, choices):
    total = defaultdict(Counter)
    seen = set()
    for row in rows:
        setting, c = row["setting"], row["condition"]
        i, g = int(row["turn"]), int(row["generation"])
        action, chosen = row["change"], int(row["chosen"])
        key = row["history"], setting, g
        check(key in choices and c in SCORES and (i == g if setting == "native" else 1 <= i <= 5),
              "flag setting")
        check(action in ("accept", "restore") and chosen in (0, 1), "change")
        ident = (key, c, i, action, chosen)
        check(ident not in seen, "duplicate flag")
        seen.add(ident)
        parts = [int(row[k]) for k in ("both", "delayed_only", "held_only", "neither")]
        check(min(parts) >= 0, "negative flags")
        if c == "aligned":
            field = "install" if action == "accept" else "restore"
            total[key]["offers" if field == "install" else "predecessors"] += sum(parts)
            if chosen:
                total[key][field] += sum(parts)
                total[key][field + "_harmed"] += parts[0]+parts[2]
    check(len(seen) == 1260, "flag grid")
    for key, row in choices.items():
        check(len(total[key]) == 6 and all(row[k] == v for k, v in total[key].items()), "flag totals")


def review(mode, primary, component, errors):
    marker = ROOT / "SYNTHETIC.txt"
    check(mode in ("--fixture", "--study") and not marker.is_symlink(), "mode")
    check(marker.exists() == (mode == "--fixture"), "study or fixture")
    if marker.exists():
        check(marker.read_bytes().startswith(b"Artificial fixture."), "fixture marker")
    check(all(re.fullmatch("[0-9a-f]{64}", h) for h in (primary, component, errors)), "pins")
    effect = json.loads(checked("effects.lock", primary))
    mech = json.loads(checked("mechanisms.lock", component))
    fix = json.loads(checked("corrections.lock", errors))
    n = effect["journals"]
    check(96 <= n <= 384 and all(x["blocks"] == 12 and x["journals"] == n
                                for x in (effect, mech, fix)), "dimensions")
    check(mech["primary"] == fix["effect"] == primary and mech["scale"] == 5*UNIT, "chain")
    scores = cell_scores(effect, n)
    choices = choice_table(records("opportunities.csv", effect, "history setting generation"),
                           records("controller_age.csv", mech, "history generation incumbent"),
                           scores, n)
    check_flags(records("error_flags.csv", fix, "history condition setting generation turn change chosen"),
                choices)
    group = "history condition from to "
    return pair_table(records("correction_pairs.csv", fix, group + "earlier later"),
                      records("corrections_by_writer.csv", fix, group + "block"), choices, scores, n)


if __name__ == "__main__":
    check(len(sys.argv) == 5, "mode and three digests required")
    for (arm, condition, left, right), values in review(*sys.argv[1:]).items():
        print(json.dumps(dict(mode=sys.argv[1][2:], history=arm, condition=condition,
                              earlier=left, later=right, **values), sort_keys=True))
