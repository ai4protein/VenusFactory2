"""Separate program changes, changes of selected positions and signed hit changes."""
from collections import Counter, defaultdict
import sys

from analysis_tables import PANELS, agree, scores
import article_bounds as b
from verify_usage import ARMS, ROOT, artifact, check, valid

BEFORE = ("n", "different_ranker", "different_set", "replaced_positions")
AUTH = ("different_transfer", "different_reviewer", "exposed_to_review_change")
AFTER = ("gained", "lost", "diff_set_same_hits", "extra_hits", "lost_hits")
CONTROL = ("no_review_return", "no_rank_return")


def tests(data):
    """Each yield contains one potential change of a list, with no target labels."""
    paths = {tuple(row[:-1]): row[-1] for row in data["choices"]}
    check(len(paths) == len(data["choices"]) == 189)
    for m, arm in enumerate(ARMS):
        masks = data["masks"][m]

        def compare(label, who, g, menu, left, right, decision=None):
            return (label, who, g, menu), left, right, masks[left], masks[right], decision

        active, latest = 0, 0
        for g, step in enumerate(paths["native", m], 1):
            new = step[2]
            offered = latest if masks[g] is None else g
            yield compare("installed_step", arm, g, "own", new, active)
            yield compare("draft_step", arm, g, "own", offered, latest)
            yield compare("installed_vs_draft", arm, g, "own", new, offered)
            latest, active = offered, new
        for mode in CONTROL:
            yield compare("with_vs_" + mode, arm, 5, "own", active, paths[mode, m][-1][2])

        for source, name in enumerate(ARMS):
            which = "own" if m == source else "foreign"
            base = paths["S", source, 1, m]
            for g in range(6):
                succession = paths["S", source, g, m]
                full = paths["F", source, g, m]
                masked = paths["Z", source, g, m]
                check(full[0][2] == masked[0][2] and succession[0][2] == base[0][2])
                divergence = False
                for t in range(1, 5):
                    yield compare("history", name, g, which, full[t][2], masked[t][2])
                    if g != 1:
                        different_action = succession[t - 1][1] != base[t - 1][1]
                        different_id = succession[t - 1][3] != base[t - 1][3]
                        divergence |= different_id
                        check(divergence or (not different_action and succession[t][2] == base[t][2]))
                        yield compare("succession_vs_G1", name, g, which, succession[t][2], base[t][2],
                                      (different_action, different_id, divergence))


def add(c, left, right, pick, prior, decision, weight, outcome):
    check(type(weight) is int and weight > 0)
    check(type(pick) is type(prior) is int and pick.bit_count() == prior.bit_count() == 16)
    check(0 <= pick < 2**80 and 0 <= prior < 2**80)
    check(left != right or pick == prior)
    swap = (pick ^ prior).bit_count() // 2
    c["n"] += 1
    c["different_ranker"] += int(left != right)
    c["different_set"] += int(swap > 0)
    c["replaced_positions"] += swap
    if decision is not None:
        for key, flag in zip(AUTH, decision, strict=True):
            c[key] += int(flag)
    c["weight"] += weight
    c["bound"] += swap * weight
    if outcome is not None:
        check(type(outcome) is int and 0 <= outcome < 2**80)
        gain = (pick & outcome).bit_count() - (prior & outcome).bit_count()
        check(abs(gain) <= swap)
        c["gained"] += int(gain > 0)
        c["lost"] += int(gain < 0)
        c["diff_set_same_hits"] += int(gain == 0 and swap > 0)
        c["extra_hits"] += max(0, gain)
        c["lost_hits"] += max(0, -gain)
        c["positive_contribution"] += weight * max(0, gain)
        c["negative_contribution"] += weight * max(0, -gain)


def difference(values, name, arm, g, menu):
    extra = "+" if menu == "own" else "*"
    if name == "succession_vs_G1":
        return values["S" + extra, arm, g] - values["S" + extra, arm, 1]
    if name == "history":
        return values["L" + extra, arm, g]
    if name in ("installed_step", "draft_step"):
        metric = "N" if name == "installed_step" else "D"
        return values[metric, arm, g] - values[metric, arm, g - 1]
    if name == "installed_vs_draft":
        return values["N", arm, g] - values["D", arm, g]
    check(name.removeprefix("with_vs_") in CONTROL)
    return values["N", arm, g] - values[name.removeprefix("with_vs_"), arm, g]


def tables(grouped, sample, expectations):
    initial, scored = [], []
    for labels, row in sorted(grouped.items()):
        panel, name, arm, g, menu = labels
        transfers = name == "succession_vs_G1"
        per = (4 if menu == "own" else 8) if name == "history" or transfers else 1
        check(row["n"] == sample[panel] * per)
        check(0 <= row["different_set"] <= row["different_ranker"] <= row["n"])
        check(row["different_set"] <= row["replaced_positions"] <= 16 * row["different_set"])
        if transfers:
            check(row["different_ranker"] <= row["exposed_to_review_change"] <= row["n"])
        divisor = row["weight"] * 16
        initial.append([*labels, *(row[k] for k in BEFORE), *(row[k] if transfers else None for k in AUTH),
                        row["bound"] / divisor])
        if expectations is not None:
            check(row["gained"] + row["lost"] + row["diff_set_same_hits"] == row["different_set"])
            a, b0 = row["positive_contribution"], row["negative_contribution"]
            check(0 <= a + b0 <= row["bound"])
            agree((a - b0) / divisor, difference(expectations[panel], name, arm, g, menu))
            scored.append([*labels, row["n"], row["different_set"], *(row[k] for k in AFTER),
                           a / divisor, b0 / divisor, (a - b0) / divisor])
    check(len(initial) == len(sample) * 3 * (17 + 22))
    check(len(scored) == (len(initial) if expectations is not None else 0))
    return initial, scored


def compute(groups, ids, source, weights, sample, outcomes=None, expected=None):
    check((outcomes is None) == (expected is None))
    bins = defaultdict(Counter)
    population = Counter()
    for key, record in source:
        panel = groups[key][0]
        population[key] += 1
        truth = None if outcomes is None else outcomes[key]
        for label, *info in tests(record):
            add(bins[(panel, *label)], *info, weights[panel][key], truth)
    check(population == dict.fromkeys(ids, 12))
    return tables(bins, sample, expected)


def build(review, target=None):
    groups, ids, seals, _ = b.materials(review)
    weights = {key: b.layout(groups, key, False)[0] for key in PANELS}
    early, late = compute(groups, ids, b.records(ids, seals), weights, b.SAMPLES, *(target or ()))
    return ({"list_changes.csv": b.csv_bytes(
        "panel comparison arm revision menu " + " ".join((*BEFORE, *AUTH)) + " mean_displaced_fraction", early)},
        {"hit_changes.csv": b.csv_bytes(
         "panel comparison arm revision menu n different_set " + " ".join(AFTER) +
         " positive_contribution negative_magnitude net", late)} if late else None)


def labels(final):
    report = artifact("results.lock", final)
    targets = artifact("target.lock", report["targets"])
    check(targets["role"] == "endpoints")
    review = targets["prior"]
    check(artifact("review.lock", review)["routes"] == report["decisions"])
    series = artifact("trajectories.json", report["public"]["trajectories.json"])
    values = {key: scores(series["panels"][key]) for key in PANELS}
    _, ids, _, _ = b.materials(review)
    raw = b.private("endpoints_labels.json", targets["sha256"])
    check(set(raw) == set(map(str, ids)))
    complete = {}
    for key in ids:
        marks = raw[str(key)]["target"]
        check(len(marks) == 80 and all(type(v) is int and v in (0, 1) for v in marks))
        complete[key] = sum(v << j for j, v in enumerate(marks))
    return review, (complete, values)


def run(args):
    check(len(args) == 2 and args[0] in ("--record-scope", "--check-scope", "--record", "--check"))
    check(valid(args[1]))
    if args[0] == "--record-scope":
        check(all(not (ROOT / k).exists() for k in ("target.lock", "results.lock", "outcomes.json")))
    pre = args[0].endswith("-scope")
    create = args[0].startswith("--record")
    initial, scored = build(args[1]) if pre else build(*labels(args[1]))
    b.deliver(initial, create and pre)
    if not pre:
        b.deliver(scored, create)


if __name__ == "__main__":
    run(sys.argv[1:])
