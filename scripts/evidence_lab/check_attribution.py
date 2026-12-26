"""Read-only reconstruction of the matched literature feedback experiment.

Only standard-library imports. Verify the input files and reconstruct histories
from topic counts and sealed requests. Do not execute any archived code or call
a model. Checks establish internal consistency, not the identity of the provider,
the source of the counts or exclusive access to the test labels.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import combinations, product
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STUDY = "docs/rsi/attribution-study"
INPUTS = (
    f"{STUDY}/PROTOCOL.md", f"{STUDY}/cohort.json",
    "scripts/evidence_lab/run_attribution.py", "scripts/evidence_lab/attribution_corpus.py",
    "scripts/evidence_lab/score_attribution.py", "scripts/evidence_lab/run_feedback.py",
    "src/agent/scientist/evidence_lab/feedback_attribution.py",
    "src/agent/scientist/evidence_lab/screening.py",
    "src/agent/scientist/literature_fallback/desktop.py",
)
INSTRUCTION = "15897ce35705e2fded7dba10545fd1e433cf0b10121f1f3714a4008eee3d7621"
MODEL = "gpt-6.3-astra"
CHAINS = range(1, 7)
ARMS = ("truth", "sham", "state", "empirical")
COUNTERS = ("input_tokens", "output_tokens", "total_tokens", "cached_input_tokens", "reasoning_output_tokens")
FIELDS = ("id", "error", "seconds", "version", "reconnections", "https_retry", *COUNTERS)
INITIAL = dict(carry=0, gate=0, cuts=[0]*9)
CELLS = [x + y for x, y in product("-0+", repeat=2)]
ACTIONS = ("reject", "rollback", "accept")


def require(test, message):
    if not test:
        raise ValueError(message)


def unique(items):
    obj = dict(items)
    require(len(items) == len(obj), "Duplicate key")
    return obj


def invalid(value):
    raise ValueError("Nonfinite number")


def loads(data):
    return json.loads(data, object_pairs_hook=unique, parse_constant=invalid)


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def load_bytes(path):
    require(path.is_file() and not path.is_symlink(), f"Missing or linked {path.name}")
    return path.read_bytes().replace(b"\r\n", b"\n")


def match(expected, actual, where):
    """Check every field, including exact discrete counts and failure records."""
    if isinstance(expected, dict):
        require(type(actual) is dict and expected.keys() == actual.keys(), f"{where}: different keys")
        return max((match(v, actual[k], f"{where}/{k}") for k, v in expected.items()), default=0.)
    if isinstance(expected, list):
        require(type(actual) is list and len(expected) == len(actual), f"{where}: wrong length")
        return max((match(v, actual[i], f"{where}/{i}") for i, v in enumerate(expected)), default=0.)
    if type(expected) is float:
        require(type(actual) in (int, float) and abs(expected - actual) <= 1e-10, f"{where}: number differs")
        return abs(expected - actual)
    require(type(expected) is type(actual) and expected == actual, f"{where}: mismatch")
    return 0.


def schedule():
    for g, chain in product(range(1, 5), CHAINS):
        count = 1 if g == 1 else 3
        for j in range(count):
            arm = "shared" if g == 1 else ARMS[(g + chain + j) % 3]
            yield g, chain, arm, f"g{g}-c{chain}-{arm}"


def assign(names, label):
    order = sorted(names, key=lambda s: digest(f"vf-trio|{label}|{s}"))
    n = len(order) - len(order) % 3
    return [order[i:i+3] for i in range(0, n, 3)], order[n:]


def layout(rows):
    """Round once, after taking the within-family mean recall difference."""
    seen, times, counts = set(), defaultdict(set), defaultdict(list)
    for row in rows:
        topic, name, year = row["topic"], row["family"], row["year"]
        require(type(topic) is str and topic and topic not in seen, "Repeated or invalid topic")
        seen.add(topic)
        require(type(name) is str and name and type(year) is int and 2014 <= year <= 2025, "Bad family/year")
        times[name].add(year <= 2018)
        gold, hits = row["gold"], row["hits"]
        require(type(gold) is int and gold > 0 and type(hits) is list and len(hits) == 9 and
                all(type(v) is int and 0 <= v <= min(gold, 20) for v in hits), "Invalid hit counts")
        counts[name].append([Fraction(v, gold) for v in hits])
    early = [k for k in times if times[k] == {True}]
    late = [k for k in times if times[k] == {False}]
    require(len(early) >= 144 and len(late) >= 90, "Too few disjoint families")
    averages = {k: [sum(col) / len(group) for col in zip(*group, strict=True)] for k, group in counts.items()}

    def orient(pairs):
        return [[i, j] if int(digest(f"vf-rank|{i}|{j}")[1], 16) % 2 == 0 else [j, i] for i, j in pairs]

    training = {}
    for c in CHAINS:
        trios, remainder = assign(early, c)
        training[str(c)] = dict(trios=trios, remainder=remainder)
    later, remainder = assign(late, "test")
    held = [(j-4, j) for j in range(5, 9)] + list(combinations([0, 5, 6, 7, 8], 2))
    design = dict(training=training, later=later, remainder=remainder,
                  mixed=sorted(k for k in times if len(times[k]) == 2),
                  development_pairs=orient(combinations(range(5), 2)), evaluation_pairs=orient(held))
    return design, averages


def panels(averages, groups, pairs):
    return [[[round((averages[k][j] - averages[k][i])*10000) for k in trio]
             for i, j in pairs] for trio in groups]


def derange(rows, key):
    """Rotate outcome indices. Equal outcome values can still be exchanged."""
    indices = sorted(range(len(rows)), key=lambda j: digest(f"vf-null|{key}|{j}"))
    require(len(indices) >= 2, "Need at least two changes")
    out = [list(r) for r in rows]
    for i, donor in enumerate(indices):
        out[indices[i-1]][2] = rows[donor][2]
    return out


def cell(x, y):
    return ("-" if x < 0 else "+" if x > 0 else "0") + ("-" if y < 0 else "+" if y > 0 else "0")


def action(rule, x, y):
    if x <= rule["gate"]:
        return "reject"
    cut = rule["cuts"][CELLS.index(cell(x, y))]
    return "accept" if 100*(y-cut) + rule["carry"]*(x-y) > 0 else "rollback"


def loss(choice, z):
    return max(-z if choice == "accept" else z, 0)


def history(rule, groups):
    table = {s: [0]*7 for s in CELLS}
    for group in groups:
        for x, y, z in group:
            row = table[cell(x, y)]
            for j, v in enumerate((1, x, y, z)):
                row[j] += v
            choice = action(rule, x, y)
            row[4+ACTIONS.index(choice)] += loss(choice, z)
    return table


def empirical(groups):
    sums = Counter()
    for group in groups:
        for x, y, z in group:
            sums[cell(x, y)] += z
    return dict(gate=-10001, carry=50, cuts=[10000 if sums[k] < 0 else -10001 if sums[k] > 0 else 0
                                          for k in CELLS])


def parse(raw):
    try:
        answer = loads(raw)
        require(type(answer) is dict and set(answer) == {"hypothesis", "rationale", "falsifier", "program"}
                and all(type(s) is str and s.strip() for s in answer.values()), "Bad response")
        r = loads(answer["program"])
        require(type(r) is dict and r.keys() == INITIAL.keys() and type(r["cuts"]) is list and
                len(r["cuts"]) == 9 and type(r["carry"]) is int and 0 <= r["carry"] <= 100 and
                all(type(t) is int and -10001 <= t <= 10000 for t in [r["gate"], *r["cuts"]]), "Bad rule")
        return r, None
    except (TypeError, ValueError, RecursionError):
        return None, "invalid_program"


def request(row, name, chain, g, current, past):
    require(row["id"] == name and row["requested"] == MODEL and row["effort"] == "ultra", "Changed slot")
    question, raw = row["prompt"], row.get("raw")
    require(type(question) is str and digest(question) == row["prompt_sha256"], "Question hash")
    prefix, _, tail = question.rpartition("\n")
    require(digest(prefix + "\n") == INSTRUCTION, "Changed instruction")
    expected = dict(chain=chain, generation=g, current=current, previous=history(current, past) if past else {})
    require(tail == json.dumps(expected, separators=(",", ":"), sort_keys=True), f"{name}: history differs")
    if isinstance(raw, str):
        require(digest(raw) == row["answer_sha256"], "Answer hash")
        require(len(raw) <= 8000 or row.get("error") == "oversize_response", "Unflagged oversize response")
    else:
        require(row.get("error") and not row.get("answer_sha256"), "Missing response status")
    if row.get("error"):
        require(type(row["error"]) is str, "Invalid failure status")
        return None, row["error"]
    return parse(raw)


def accounting(rows):
    for r in rows:
        for k in COUNTERS:
            require(r.get(k) is None or type(r[k]) is int and r[k] >= 0, f"Invalid {k}")
        a, b = r.get("input_tokens"), r.get("output_tokens")
        require(r.get("total_tokens") == (None if a is None or b is None else a+b), "Token total")
        for parent, part in ((a, "cached_input_tokens"), (b, "reasoning_output_tokens")):
            require(parent is None or r.get(part) is None or r[part] <= parent, f"Impossible {part}")
    result = dict(attempts=len(rows), request_errors=sum(bool(r.get("error")) for r in rows))
    for key in COUNTERS:
        known = [r[key] for r in rows if r.get(key) is not None]
        result[key] = dict(reported_sum=sum(known) if known else None, unknown=len(rows)-len(known))
    return result


def transition(old, new, groups, error):
    row = dict(before=old, proposal=new, after=old, action="failed", error=error)
    if new is not None:
        signs = []
        for block in groups:
            diff = [loss(action(old, x, y), z) - loss(action(new, x, y), z)
                    for group in block for x, y, z in group]
            signs.append(round(Fraction(sum(diff), len(diff))))
        row.update(signals=signs, action=action(old, *signs))
        if row["action"] == "accept":
            row["after"] = new
    return row


def reconstruct(design, averages, receipts):
    costs = {arm: [] for arm in ("shared", *ARMS[:3])}
    for _, _, arm, name in schedule():
        costs[arm].append({k: receipts[name].get(k) for k in FIELDS})
    histories, failed = {}, {}
    for c in CHAINS:
        train = panels(averages, design["training"][str(c)]["trios"], design["development_pairs"])
        blocks = [train[b::8] for b in range(8)]
        placebo = [[derange(group, f"{c}|{b}|{i}") for i, group in enumerate(block)]
                   for b, block in enumerate(blocks)]
        for arm in ARMS:
            path, current = [], INITIAL
            for g in range(1, 5):
                offset = 2*g-2
                previous = placebo if arm == "sham" else blocks
                past = [] if arm == "state" else [grp for block in previous[:offset] for grp in block]
                if arm == "empirical":
                    rule, error = empirical(past), None
                else:
                    name = f"g{g}-c{c}-" + ("shared" if g == 1 else arm)
                    rule, error = request(receipts[name], name, c, g, current, past)
                    if error:
                        failed[name] = error
                row = transition(current, rule, blocks[offset:offset+2], error)
                if arm != "empirical":
                    row["slot"] = name
                current = row["after"]
                path.append(row)
            histories[f"{c}-{arm}"] = path
    return dict(histories=histories, usage=costs), failed


def signs(values):
    obs = Counter((x > 0)-(x < 0) for x in values)
    return dict(wins=obs[1], losses=obs[-1], ties=obs[0])


def quantile():
    """Student t(5) via its trigonometric integral, six two-sided tests."""
    left, right = 0., math.pi/2
    for _ in range(55):
        a = (left+right)/2
        area = a + 2*math.sin(2*a)/3 + math.sin(4*a)/12
        if area < math.pi*(.5-.05/12):
            left = a
        else:
            right = a
    return math.sqrt(5)*math.tan((left+right)/2)


def estimate(gains, name):
    # The keys address a path, a disjoint family trio and a proposal.
    n = len(gains)
    total = sum(gains.values())
    mean = total / (100*n)
    out = dict(pp=mean)
    for i, axis in enumerate(("chain", "cluster", "proposal")):
        groups, counts = Counter(), Counter()
        for key, gain in gains.items():
            groups[key[i]] += gain
            counts[key[i]] += 1
        require(len(set(counts.values())) == 1 and len(groups) > 1, "Unbalanced sample")
        omitted = [(total - groups[k])/(100*(n-counts[k])) for k in sorted(groups)]
        if axis == "proposal":
            if name == "sham":
                out["leave_proposal_pp"] = omitted
            continue
        if axis == "chain":
            out["by_chain"] = [groups[k]/(100*counts[k]) for k in sorted(groups)]
        out["leave_"+axis] = [min(omitted), max(omitted)]
        # Balanced marginal means give the same SE as this deletion calculation.
        out[axis+"_se"] = math.sqrt(math.fsum((x-mean)**2 for x in omitted)*(len(groups)-1)/len(groups))
    out["se"] = math.hypot(out["chain_se"], out["cluster_se"])
    width = quantile()*out["se"]
    out["adjusted"] = [mean-width, mean+width]
    if name != "acceleration":
        out["paired"] = signs(gains.values())
    return out


def evaluate(rules, panel, previous=None):
    records = {}
    for chain, rule in enumerate(rules):
        for k, group in enumerate(panel):
            for j, (x, y, z) in enumerate(group):
                a = action(rule, x, y)
                records[chain, k, j] = (a, loss(a, z))
    scale = 100*len(records)
    summary = dict(actions={}, mistakes={}, costs_pp={},
                   regret_pp=sum(loss for _, loss in records.values())/scale)
    for a in ACTIONS:
        values = [v for decision, v in records.values() if decision == a]
        summary["actions"][a] = len(values)
        summary["mistakes"]["false_"+a] = sum(v > 0 for v in values)
        summary["costs_pp"]["false_"+a] = sum(values)/scale
    if previous is not None:
        updates = [(previous[k][0], a) for k, (a, _) in records.items()]
        savings = [previous[k][1]-v for k, (_, v) in records.items()]
        summary.update(changed_actions=sum(a != b for a, b in updates),
                       changed_choices=sum((a == "accept") != (b == "accept") for a, b in updates),
                       adjacent_gain_pp=sum(savings)/scale, paired=signs(savings))
    return summary, records


def score(paths, panel):
    held = dict(clusters=len(panel), proposals=len(panel[0]), chains=len(CHAINS),
                future=signs(z for group in panel for x, y, z in group))
    arms, costs = {}, {}
    for arm in ARMS:
        arms[arm] = []
        old = None
        for g in range(5):
            rules = [paths[f"{c}-{arm}"][g-1]["after"] if g else INITIAL for c in CHAINS]
            result, old = evaluate(rules, panel, old)
            arms[arm].append(result)
            costs[arm, g] = {key: value for key, (_, value) in old.items()}
    constants = dict(keep=dict(INITIAL, gate=10000),
                     accept=dict(INITIAL, gate=-10001, cuts=[-10001]*9),
                     mean=dict(INITIAL, gate=-10001, carry=50))
    controls = {k: evaluate([rule], panel)[0] for k, rule in constants.items()}
    final = costs["truth", 4]
    refs = dict(initial=costs["truth", 0], g1_to_g4=costs["truth", 1],
                acceleration={k: 2*costs["truth", 2][k]-costs["truth", 0][k] for k in final})
    refs.update({arm: costs[arm, 4] for arm in ARMS[1:]})
    contrasts = {name: estimate({k: ref[k]-v for k, v in final.items()}, name) for name, ref in refs.items()}
    return dict(panel=held, controls=controls, arms=arms, contrasts=contrasts)


def verify(root=ROOT):
    base = root / STUDY
    folder = base / "calls"
    slots = [item[-1] for item in schedule()]
    require(folder.is_dir() and not folder.is_symlink() and
            {p.name for p in folder.iterdir()} == {n+".json" for n in slots}, "Missing or extra attempt")
    lock = loads(load_bytes(base / "locked.json"))
    dispatch = load_bytes(base / "dispatch.json")
    files = {name: load_bytes(folder / (name+".json")) for name in slots}
    match(dict(dispatch=sha256(dispatch).hexdigest(),
               receipts={name: sha256(b).hexdigest() for name, b in files.items()}), lock, "seal")
    data = {p: load_bytes(root / p) for p in INPUTS}
    design, averages = layout(loads(data[f"{STUDY}/cohort.json"])["rows"])
    match(dict(sha={p: sha256(b).hexdigest() for p, b in data.items()}, slots=slots, model=MODEL,
               timeout=360, effort="ultra", design=design), loads(dispatch), "dispatch")
    receipts = {k: loads(v) for k, v in files.items()}
    totals = accounting(list(receipts.values()))
    by_arm = {arm: accounting([r for k, r in receipts.items() if k.endswith("-"+arm)])
              for arm in ("shared", *ARMS[:3])}
    decisions, failed = reconstruct(design, averages, receipts)
    match(decisions, loads(load_bytes(base / "decisions.json")), "decisions")
    panel = panels(averages, design["later"], design["evaluation_pairs"])
    scores = score(decisions["histories"], panel)
    error = match(scores, loads(load_bytes(base / "results.json")), "results")
    return dict(sealed_sha256=sha256(load_bytes(base / "locked.json")).hexdigest(),
                totals=totals, by_arm=by_arm, failed_slots=failed,
                verified_upgrades=sum(len(path) for path in decisions["histories"].values()),
                panel=scores["panel"], max_abs_error=error,
                contrasts_pp={k: v["pp"] for k, v in scores["contrasts"].items()},
                final={k: v[-1] for k, v in scores["arms"].items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository or unpacked archive root")
    print(json.dumps(verify(parser.parse_args().root), indent=2, sort_keys=True))
