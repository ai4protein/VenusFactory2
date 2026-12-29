"""Independent early-only linkage-scale capacity audit, Python 3.10+, Git, standard library.

The mixed public shard is accessed through four unbuffered lines only, without
Git extraction, speculative read-ahead, whole-file hashing or a fifth line.
No study modules or private files. The only output is an aggregate JSON report.
"""

from collections import Counter, defaultdict
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
import argparse
import json
from math import exp, fsum, isqrt
import os
from pathlib import Path
import statistics
import subprocess

PIN = "de5c577af8dcefda2ed3787b540695de87ae4fd1"
METHOD = "145d1db5d97a3d994f446ab0f2781669c4b8aeb1"
ROOT = "docs/rsi/linkage-scale/"
U = 10**6
STOP = 404
ORDER = (1, 3, 5, 6, 11, 0)


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def raw(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def sha(data):
    return sha256(data).hexdigest()


def early_only(worktree):
    env = dict(
        os.environ,
        GIT_NO_LAZY_FETCH="1",
        GIT_ALLOW_PROTOCOL="",
        GIT_OPTIONAL_LOCKS="0",
        GIT_NO_REPLACE_OBJECTS="1",
    )

    def git(*args):
        return subprocess.check_output(["git", "-C", str(worktree), *args], env=env)

    git("merge-base", "--is-ancestor", METHOD, PIN)
    files = {}

    def blob(name):
        require(
            name
            in (
                "early.json",
                "capacity.json",
                "design_00.jsonl",
                "design_01.jsonl",
                "design_02.jsonl",
                "design_03.jsonl",
                "design_04.jsonl",
            ),
            "unexpected source",
        )
        data = git("cat-file", "blob", PIN + ":" + ROOT + name)
        files[name] = sha(data)
        return data

    answers = json.loads(blob("early.json"))
    recorded = json.loads(blob("capacity.json"))
    require(
        answers["phase"] == "early" and files["early.json"] == recorded["disclosed"], "early digest"
    )
    expect = [
        (j, s, k)
        for j in range(STOP)
        for s in range(2)
        for k in range(8 + s)
        if not (s == 1 and k == 4)
    ]
    require(len(expect) == len(answers["rows"]) == 6464, "opening count")
    openings = {}
    secrets_seen = set()
    for loc, fields in zip(expect, answers["rows"], strict=True):
        require(len(fields) == 5 and tuple(fields[:3]) == loc, "early address")
        column, salt = fields[3:]
        require(
            type(column) is int
            and 0 <= column < 12
            and len(salt) == 64
            and salt not in secrets_seen,
            "opened column",
        )
        secrets_seen.add(salt)
        tag = sha(raw(["linkage-scale", answers["plan"], *fields]))
        openings[loc] = column, tag
    lines = []
    for name in (
        "design_00.jsonl",
        "design_01.jsonl",
        "design_02.jsonl",
        "design_03.jsonl",
        "design_04.jsonl",
    ):
        batch = blob(name).splitlines(keepends=True)
        require(len(batch) == 80, "full early shard length")
        lines.extend(batch)
    mixed = ROOT + "design_05.jsonl"
    path = worktree / mixed
    require(path.resolve() == path.absolute() and not path.is_symlink(), "mixed path")
    obj = git("rev-parse", "--verify", PIN + ":" + mixed).strip()
    require(git("ls-files", "--stage", "--", mixed).split()[1] == obj, "mixed shard index")
    require(path.stat().st_size == int(git("cat-file", "-s", obj.decode())), "mixed shard size")
    with path.open("rb", buffering=0) as stream:
        for j in range(400, STOP):
            line = bytearray()
            while True:
                octet = stream.read(1)
                require(octet and len(line) < 75000, "missing early newline")
                line += octet
                if octet == b"\n":
                    break
            require(json.loads(line)["j"] == j, "mixed shard prefix")
            lines.append(bytes(line))
        require(stream.tell() == sum(map(len, lines[400:])), "prefix boundary")
    files["design_05.jsonl_first_four_lines_only"] = sha(b"".join(lines[400:]))
    material = []
    for j, line in enumerate(lines):
        rec = json.loads(line)
        require(j < STOP and rec["j"] == j and raw(rec) == line, "early component")
        examples = []
        for s in range(2):
            group = []
            for k in range(8 + s):
                if s == 1 and k == 4:
                    continue
                c, h = openings[j, s, k]
                require(rec["commitments"][s][k] == h, "early commitment")
                matrix = rec["matrices"][s][k]
                require(len(matrix) == 12 and all(len(r) == 12 for r in matrix), "feature shape")
                require(
                    all(type(v) is int and 0 <= v <= U for r in matrix for v in r), "feature range"
                )
                group.append((matrix, c))
            require(len(set(c for _, c in group)) == 8, "candidate reuse")
            examples.extend(group)
        material.append(examples)
    require(len(material) == STOP, "component count")
    return material, recorded, files


def fit(rows):
    # Simultaneous penalized conditional-logit updates, frozen fitting subset only.
    examples = [([[x / U for x in r] for r in m], c) for g in rows[:20] for m, c in g]
    require(len(examples) == 320, "conventional fit count")
    w = [0.0] * 12
    for epoch in range(200):
        accumulation = [[] for _ in w]
        for m, c in examples:
            prob = [exp(fsum(x * t for x, t in zip(vector, w))) for vector in m]
            z = fsum(prob)
            for col, obs, xs in zip(accumulation, m[c], zip(*m)):
                col.append(obs - fsum(p * x for p, x in zip(prob, xs)) / z)
        w = [t + 0.3 * (fsum(ls) / len(examples) - 0.03 * t) for t, ls in zip(w, accumulation)]
    return [round(t * U) for t in w]


@lru_cache(None)
def tied(greater, same, base):
    scale = U if base == 0 else 10**12
    return round(scale * sum(F(1, base + greater + i + 1) for i in range(same)) / same)


def rr(scores, i, base=0):
    return tied(sum(s > scores[i] for s in scores), scores.count(scores[i]), base)


def rankings(m, c, weights):
    ordinary = [[row[k] for row in m] for k in ORDER]
    fusion = [sum(rr(a, i, 60) for a in ordinary) for i in range(12)]
    linear = [sum(x * y for x, y in zip(r, weights)) for r in m]
    return [rr(v, c) for v in [*ordinary, fusion, linear]]


def reconstruct_scores(inputs, weights):
    table = {}
    for j, examples in enumerate(inputs):
        q = [rankings(m, c, weights) for m, c in examples]
        table[j] = [list(zip(*q[p : p + 4])) for p in range(0, 16, 4)]
    return table


def average(xs):
    return round(F(sum(xs), len(xs)))


def menu():
    # Four strata, two starting methods per offset in a stratum.
    triples = []
    for stratum in range(4):
        for delta, new_delta in [(1, 2), (2, 5), (3, 7)]:
            first = (stratum - delta + 1) % 4
            for s in (first, first + 4):
                triples.append((s, (s + delta) % 8, (s + new_delta) % 8))
    require(len(triples) == len(set(triples)) == 24, "menu")
    return triples


TRIPLES = menu()


def offers(origin):
    result = []
    for start, previous_challenger, offer in TRIPLES:
        if sum(origin[previous_challenger]) > sum(origin[start]):
            result.append((previous_challenger, offer, start))
        else:
            result.append((start, offer))
    return result


def difference(xs, ys):
    return [x - y for x, y in zip(xs, ys)]


def rounded_se(a):
    # Nearest integer to sqrt((4*sum(x^2)-sum(x)^2)/48), ties to even.
    radicand = F(4 * sum(x * x for x in a) - sum(a) ** 2, 48)
    root = isqrt(int(radicand))
    middle = F((2 * root + 1) ** 2, 4)
    return root + int(radicand > middle or (radicand == middle and root % 2))


def view(actions, k, before, after):
    i, j = actions[0], actions[k]
    gain = difference(after[j], after[i])
    rival = average(difference(after[actions[3 - k]], after[i])) if len(actions) == 3 else 0
    return [
        average(difference(before[j], before[i])),
        average(gain),
        rounded_se(gain),
        sum(x > 0 for x in gain) * U // 4,
        sum(x < 0 for x in gain) * U // 4,
        int(k == 2) * U,
        rival,
        int(len(actions) == 3) * U,
        average(after[i]),
    ]


def row(actions, k, fields):
    i, j = actions[0], actions[k]
    return (
        [1.0]
        + [v / U for v in fields]
        + [float(x == i) for x in range(8)]
        + [float(x == j) for x in range(8)]
    )


def ridge(inputs):
    # Symmetric weighted normal equations with a 0.02 penalty on every coefficient.
    denom = fsum(w for _, _, w in inputs)
    variables = list(zip(*(x for x, y, w in inputs)))
    responses = [y for x, y, w in inputs]
    n = len(variables)
    aug = []
    for i, vector in enumerate(variables):
        v = [x * w / denom for x, (_, _, w) in zip(vector, inputs)]
        line = [fsum(p * q for p, q in zip(v, other)) for other in variables + [responses]]
        line[i] += 0.02
        aug.append(line)
    for p in range(n):
        scale = aug[p][p]
        require(scale > 0, "ridge pivot")
        base = [v / scale for v in aug[p]]
        for j in range(n):
            if j == p:
                aug[j] = base
                continue
            ratio = aug[j][p]
            aug[j] = [x - y * ratio for x, y in zip(aug[j], base)]
    return [a[-1] for a in aug]


def adaptation(table, ids):
    # For this root only, credit is later advantage, weight is 1, and the choice
    # ignores role bins. Thus the final ordered-pair memory is the average of
    # per-component means, with the number of components as mass.
    by_method = defaultdict(list)
    samples = defaultdict(list)
    examples = []
    for j in ids:
        first, audit, _, later = table[j]
        measured = [average(xs) for xs in later]
        by_local = defaultdict(list)
        for opts in offers(first):
            by_method[opts[1]].append(measured[opts[1]])
            for k in range(1, len(opts)):
                ref, alt = opts[0], opts[k]
                gain = measured[alt] - measured[ref]
                by_local[ref, alt].append(gain)
                examples.append(
                    (row(opts, k, view(opts, k, first, audit)), gain / U, 1 / (len(opts) - 1))
                )
        for pair, gains in by_local.items():
            samples[pair].append(F(sum(gains), len(gains)))
    require(
        len(by_method) == 8 and all(len(v) == 3 * 16 for v in by_method.values()), "balanced offers"
    )
    prior = [average(by_method[m]) for m in range(8)]
    bank = {
        key: (round(sum(xs) / len(xs)), round(F(U * len(xs), len(xs) + 4)))
        for key, xs in samples.items()
    }
    return prior, bank, ridge(examples)


def argbest(vals):
    return max(range(len(vals)), key=vals.__getitem__)


def choose_methods(options, before, after, training):
    prior, bank, beta = training
    actions = [[] for _ in range(8)]
    for options_i in options:
        scores = [[0] * 8]
        for k in range(1, len(options_i)):
            base, rival = options_i[0], options_i[k]
            fields = view(options_i, k, before, after)
            gain0, gain1, se = fields[:3]
            credit, mass = bank.get((base, rival), (0, 0))
            # Evaluate the root expression once in fixed-point arithmetic.
            adjusted = round(F(gain1) + F(credit * mass, 2 * U))
            adjusted = max(-U, min(U, adjusted))
            lin = round(U * fsum(x * w for x, w in zip(row(options_i, k, fields), beta)))
            scores.append(
                [
                    adjusted,
                    gain1,
                    gain1 - se,
                    gain0 + gain1,
                    prior[rival] - prior[base],
                    credit,
                    lin,
                    gain1 if k == 1 else -2 * U,
                ]
            )
        for actor, vector in enumerate(zip(*scores)):
            actions[actor].append(argbest(vector))
    return actions


def selector_views(options, actions, b1, anchor):
    out = []
    for actor in actions:
        seq = [b1[q[k]][anchor] for q, k in zip(options, actor)]
        out.append([average(seq[i : i + 6]) for i in range(0, 24, 6)])
    return out


def choose_gate(options, observed):
    return [argbest([average(difference(observed[m], observed[q[0]])) for m in q]) for q in options]


def selector_prices(options, actions, terminal):
    return [sum(terminal[q[k]] for q, k in zip(options, actor)) for actor in actions]


def winners(vals):
    return tuple(i for i, x in enumerate(vals) if x == max(vals))


def audit_component(options, selected, reused, natural, rotated, size, observed):
    c = Counter()
    detail = Counter()
    distinct = set()
    unique_errors = set()
    gap = 5000 * size
    change = 0
    for opts, pick, old in zip(options, selected, reused, strict=True):
        y = [natural[k] for k in opts]
        null = [rotated[k] for k in opts]
        c["decisions"] += 1
        c["restore_eligible"] += int(len(opts) == 3)
        c["informative"] += int(max(y) - min(y) >= gap)
        c["optimum_changes"] += int(winners(y) != winners(null))
        c["switch"] += int(pick != old)
        c["reused_restore"] += int(old == 2)
        c[f"choice_{pick}"] += 1
        high, second = sorted(y, reverse=True)[:2]
        unique = y.index(high) if high - second >= gap else None
        if unique is not None:
            c[f"best_{unique}"] += 1
        error = high - y[pick] >= gap
        if error:
            c[f"error_{pick}"] += 1
        if y[0] - y[pick] >= gap:
            c[f"harm_{pick}"] += 1
        change += y[pick] - y[old]
        if len(opts) == 3:
            distinct.add((opts[0], opts[2]))
            delta = average(difference(observed[opts[2]], observed[opts[0]]))
            detail[
                "return_audit_above_keep"
                if delta > 0
                else ("return_audit_equal_keep" if delta == 0 else "return_audit_below_keep")
            ] += 1
            if delta > 0 and pick != 2:
                detail["audit_above_keep_other_chosen"] += 1
            if error and pick == 2:
                unique_errors.add((opts[0], opts[2]))
            if unique == 2:
                detail[
                    "correct_return"
                    if pick == 2
                    else ("missed_by_keep" if pick == 0 else "missed_by_install")
                ] += 1
            if pick == 2 and error and y[0] - y[pick] < gap:
                detail["return_error_without_threshold_harm_vs_keep"] += 1
    detail["distinct_eligible_ordered_pairs_within_components"] = len(distinct)
    detail["distinct_misused_ordered_pairs_within_components"] = len(unique_errors)
    return c, change, detail


def tally(group):
    counts = Counter()
    journals = Counter()
    detail = Counter()
    delta = []
    nonzero_errors = []
    for c, k, d in group:
        counts.update(c)
        journals.update(key for key, n in c.items() if n)
        detail.update(d)
        delta.append(k)
        if c["error_2"]:
            nonzero_errors.append(c["error_2"])
    detail_journals = Counter(key for _, _, d in group for key, n in d.items() if n)
    return (
        dict(count=dict(counts), journal=dict(journals), paired=delta),
        dict(
            count=dict(detail),
            journals=dict(detail_journals),
            error_counts_per_affected_component=sorted(nonzero_errors),
        ),
    )


def wave(table, index):
    start = 20 + 96 * index
    learning = range(start, start + 16)
    testing = list(range(start + 16, start + 96))
    training = adaptation(table, learning)
    methods = []
    approvals = []
    for i, j in enumerate(testing):
        origin, audit, approval, terminal_panel = table[j]
        offers0 = offers(origin)
        selected = choose_methods(offers0, origin, audit, training)
        reused = choose_methods(offers0, origin, origin, training)[0]
        current = [sum(x) for x in terminal_panel]
        donor = [sum(x) for x in table[testing[(i + 1) % len(testing)]][3]]
        methods.append(audit_component(offers0, selected[0], reused, current, donor, 4, audit))
        first = selector_views(offers0, selected, approval, 0)
        second = selector_views(offers0, selected, approval, 1)
        opts = offers(first)
        actions = choose_gate(opts, second)
        stale = choose_gate(opts, first)
        require(2 not in stale, "approval restored on reused evidence")
        y = selector_prices(offers0, selected, current)
        shuffled = selector_prices(offers0, selected, donor)
        approvals.append(audit_component(opts, actions, stale, y, shuffled, 96, second))
    summary = {"size": len(testing)}
    detail = {}
    for label, values in [("decision", methods), ("approval", approvals)]:
        summary[label], detail[label] = tally(values)
    return summary, detail


def summarize(waves, key):
    rows = [w[key] for w in waves]
    count, journals, seen = Counter(), Counter(), Counter()
    paired = []
    for info in rows:
        count.update(info["count"])
        journals.update(info["journal"])
        seen.update(k for k, v in info["journal"].items() if v)
        paired.extend(info["paired"])
    failure = []
    for action in range(3):
        for kind in ("error", "best"):
            name = f"{kind}_{action}"
            if journals[name] < 8:
                failure.append(
                    dict(condition=name, unit="component", minimum=8, count=journals[name])
                )
            if seen[name] < 3:
                failure.append(dict(condition=name, unit="wave", minimum=3, count=seen[name]))
    for name in ("optimum_changes", "switch"):
        if journals[name] < 16:
            failure.append(dict(condition=name, unit="component", minimum=16, count=journals[name]))
    require(len(paired) == 320 and count["decisions"] == 7680, "assessment volume")
    sd = statistics.stdev(paired)
    return dict(
        available=not failure,
        decisions=dict(count),
        journals=dict(journals),
        waves=dict(seen),
        paired_n=len(paired),
        sum_delta=sum(paired),
        sum_squared=sum(x * x for x in paired),
        sd_x1000=round(1000 * sd),
        scale_x1000=round(2800 * sd / 296**0.5),
        divisor=96 if key == "decision" else 2304,
    ), failure


def check_early(repo):
    examples, recorded, hashes = early_only(repo)
    weights = fit(examples)
    require(weights == recorded["coefficients"], "fitting coefficients")
    table = reconstruct_scores(examples, weights)
    require(sha(raw(table)) == recorded["origin"], "complete early ranking digest")
    waves = []
    diagnostics = []
    for i in range(4):
        observed, diag = wave(table, i)
        if observed != recorded["raw"][i]:
            for key in ("decision", "approval"):
                for field in ("count", "journal", "paired"):
                    if observed[key][field] != recorded["raw"][i][key][field]:
                        raise ValueError(f"Wave {i + 1} {key} {field} mismatch")
            raise ValueError("early wave shape")
        waves.append(observed)
        diagnostics.append(diag)
    results = {}
    reasons = {}
    for level in ("decision", "approval"):
        result, failures = summarize(waves, level)
        require(result == recorded["screen"][level], "pooled statistics " + level)
        results[level] = result
        reasons[level] = failures
    ok = all(s["available"] for s in results.values())
    require(recorded["qualified"] is ok and recorded["target_n"] == 296, "eligibility")
    for w in waves:
        for level in ("decision", "approval"):
            del w[level]["paired"]
    totals = {}
    for level in ("decision", "approval"):
        totals[level] = {}
        for unit in ("count", "journals"):
            totals[level][unit] = dict(
                sum((Counter(d[level][unit]) for d in diagnostics), Counter())
            )
    return dict(
        snapshot=PIN,
        protocol=METHOD,
        public_input_sha256=hashes,
        evidence="Public early components 0 through 403 only. No later values loaded.",
        early_openings_verified=6464,
        origin_sha256=sha(raw(table)),
        fitted_coefficients_match=True,
        all_per_wave_counts_and_paired_differences_match=True,
        pooled_statistics_match=True,
        capacity_pass=ok,
        failed_requirements=reasons,
        by_wave=waves,
        screen=results,
        descriptive_only_by_wave=diagnostics,
        descriptive_only_aggregate=totals,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "worktree", nargs="?", type=Path, default=Path(__file__).resolve().parents[3]
    )
    result = check_early(parser.parse_args().worktree.absolute())
    print(json.dumps(result, indent=2, sort_keys=True))
