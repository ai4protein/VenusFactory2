"""Independent, offline arithmetic replay for a completed screening study.

Requires existing locked.json and results.json. Never creates a seal, sends a model
request, or imports the screening implementation. Verification begins with archived
rank columns and recorded responses. It does not validate source feature extraction,
clock order, service identity, billing or whether a model consulted hidden data.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import itertools
import json
import math
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STUDY = ROOT / "docs/rsi/screening-study"
ARMS = ("feedback", "masked", "fixed")
PHASES = ("gate", "audit", "feedback")
FEATURES = ("seed", "lexical", "title", "positive", "contrast", "bayes")
LIBRARY = (*FEATURES, "equal")
CHAINS = range(1, 7)
TOL = 1e-8  # Absolute units of the reported statistic, including percentage points.
FOUNDER = dict(cut=1, low=[1, 0, 0, 0, 0, 0], high=[1, 0, 0, 0, 0, 0], gate=0, audit=0, carry=0)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(raw):
    def distinct(entries):
        obj = dict(entries)
        require(len(obj) == len(entries), "Duplicate JSON key")
        return obj

    return json.loads(raw, object_pairs_hook=distinct)


def compare(expected, actual, location="results"):
    if isinstance(expected, dict):
        require(isinstance(actual, dict) and expected.keys() == actual.keys(), f"{location}: fields differ")
        return max((compare(v, actual[k], f"{location}/{k}") for k, v in expected.items()), default=0)
    if isinstance(expected, list):
        require(isinstance(actual, list) and len(expected) == len(actual), f"{location}: lengths differ")
        return max((compare(x, y, f"{location}/{i}") for i, (x, y) in enumerate(zip(expected, actual))), default=0)
    if type(expected) is float:
        require(type(actual) in (float, int), f"{location}: missing number")
        diff = abs(expected - actual)
        require(diff <= TOL, f"{location}: numerical mismatch")
        return diff
    require(type(actual) is type(expected) and actual == expected, f"{location}: mismatch")
    return 0


def mean(values):
    return math.fsum(values) / len(values)


def parse_call(row):
    """Accept only a well-formed policy, preserving transport failures as recorded."""
    if row.get("error"):
        return None, row["error"]
    try:
        data = decode(row["raw"])
        require(type(data) is dict and set(data) == {"program", "rationale", "hypothesis", "falsifier"}, "schema")
        require(all(type(x) is str and x.strip() for x in data.values()), "empty")
        plan = decode(data["program"])
        require(type(plan) is dict and plan.keys() == FOUNDER.keys(), "fields")
        for name, bounds in {"cut": (1, 100), "gate": (-1000, 1000), "audit": (-1000, 1000),
                             "carry": (0, 100)}.items():
            require(type(plan[name]) is int and bounds[0] <= plan[name] <= bounds[1], "range")
        for name in ("high", "low"):
            v = plan[name]
            require(type(v) is list and len(v) == 6 and all(type(x) is int and 0 <= x <= 100 for x in v)
                    and any(v), "vector")
        return plan, None
    except (TypeError, ValueError, RecursionError, KeyError):
        return None, "invalid_program"


def rule(plan):
    return {name: plan[name] for name in ("gate", "audit", "carry")}


def policies():
    controls = {}
    for name in LIBRARY:
        w = [int(name in ("equal", feature)) for feature in FEATURES]
        controls[name] = dict(FOUNDER, low=w, high=w)
    return controls


class Pool:
    def __init__(self, name, info, raw):
        self.name = name
        self.family = info["family"]
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf8"))))
        n = len(rows)
        require(n == info["n"] and n >= 100, "Review size")
        records = {r["work"]: r for r in rows}
        self.positive = {k for k, row in records.items() if row["label"] == "1"}
        require(len(records) == n and all(r["label"] in ("0", "1") for r in rows), "Invalid review records")
        require(len(self.positive) == info["positives"] >= 4, "Inclusion count")
        seed = min(self.positive, key=lambda w: sha(f"vf-seed-v1|{name}|{w}".encode()))
        self.budget = n // 5
        initial = n // 10
        self.remaining = self.budget - initial
        self.target = len(self.positive) - 1
        self.reference = {}
        for rank, key in (("bm25", "bm25"), ("initial", "static")):
            order = sorted(records, key=lambda k: int(records[k][rank]))
            require([int(records[k][rank]) for k in order] == list(range(n)) and order[0] == seed,
                    f"Invalid order or seed in {name}")
            self.reference[key] = len(self.positive.intersection(order[1:self.budget]))
        self.pilot = len(self.positive.intersection(order[1:initial]))
        self.tail = {w: tuple(int(records[w][k]) for k in FEATURES) for w in order[initial:]}
        require(all(0 <= x <= 1000 for r in self.tail.values() for x in r), "Rank out of range")
        self.work = set(records)

    @lru_cache(maxsize=32768)
    def second_batch(self, weights):
        def order(w):
            return -sum(x * y for x, y in zip(weights, self.tail[w], strict=True)), w
        selected = sorted(self.tail, key=order)[:self.remaining]
        return len(self.positive.intersection(selected))

    def hits(self, plan):
        if isinstance(plan, str):
            return self.reference[plan]
        weights = plan["low"] if self.pilot < plan["cut"] else plan["high"]
        return self.pilot + self.second_batch(tuple(weights))


def family_scores(reviews, plan):
    grouped = defaultdict(list)
    for review in reviews:
        grouped[review.family].append(review.hits(plan) / review.target)
    return {family: mean(vals) for family, vals in sorted(grouped.items())}


def recall(reviews, plan):
    return mean(list(family_scores(reviews, plan).values()))


def action(policy, gate, audit):
    if isinstance(policy, str):
        return policy
    if 10000 * gate - policy["gate"] <= 1e-9:
        return "reject"
    blend = audit + (gate - audit) * policy["carry"] / 100
    return "accept" if 10000 * blend - policy["audit"] > 1e-9 else "rollback"


def verdict(choice, change):
    if abs(change) < 1e-12:
        return "tie"
    if (choice == "accept") == (change > 0):
        return "correct"
    return "false_" + choice


def slot(c, arm, g):
    return f"g{g}-c{c}-" + ("shared" if g == 1 else arm)


def public(item):
    visible = {k: item[k] for k in ("generation", "parent", "rule", "proposal", "action", "event")}
    if item["proposal"]:
        visible["gains_bp"] = {k: round(v * 10000, 3) for k, v in item["gains"].items()}
        visible["controls_bp"] = [round(v * 10000, 3) for v in item["controls"]]
    return visible


def transition(arm, gen, parent, old_rule, proposal, error, blocks):
    record = dict(generation=gen, parent=parent, rule=old_rule, proposal=proposal, error=error)
    if proposal is None:
        return dict(record, event="missing", action="failed", active=parent, next_rule=old_rule)
    gains = {}
    for phase in PHASES:
        pool = blocks[f"g{gen}-{phase}"]
        gains[phase] = recall(pool, proposal) - recall(pool, parent)
    pool = blocks[f"g{gen}-feedback"]
    reference = recall(pool, parent)
    controls = [recall(pool, p) - reference for p in policies().values()]
    a = action(old_rule, gains["gate"], gains["audit"])
    next_rule = rule(FOUNDER if arm == "fixed" else proposal)
    return dict(record, gains=gains, controls=controls, action=a, event=verdict(a, gains["feedback"]),
                next_rule=next_rule, active=proposal if a == "accept" else parent)


def reconstruct(receipts, blocks):
    histories = {}
    decisions = []
    for arm, c in itertools.product(ARMS, CHAINS):
        prior, policy = FOUNDER, rule(FOUNDER)
        history = []
        for g in range(1, 5):
            key = slot(c, arm, g)
            row = receipts[key]
            context = decode(row["prompt"].splitlines()[-1])
            visible = [] if arm == "masked" else [public(h) for h in history]
            compare(dict(replicate=c, generation=g, active=prior, previous_rule=policy, previous_trials=visible),
                    context, f"prompt/{key}")
            record = transition(arm, g, prior, policy, *parse_call(row), blocks)
            prior, policy = record["active"], record["next_rule"]
            history.append(record)
            decisions.append(dict(chain=c, arm=arm, slot=key, **record))
        histories[arm, c] = history
    return histories, decisions


def enumerate_panel(matrix, policy):
    """Visit every ordered triple explicitly. Cache only by complete rule in analyze()."""
    n = len(matrix)
    require(n >= 4, "Insufficient families")
    m = len(matrix[0])
    actions, events = Counter(), Counter()
    contributions = [[] for _ in range(n)]
    totals = []
    for before, after in itertools.permutations(range(m), 2):
        gains = [row[after] - row[before] for row in matrix]
        counts = Counter()
        lost = [[0] * n for _ in range(n)]
        wrong = [0] * n
        # Each cell is the number of mistakes on evaluation family k that
        # disappear if the family in that row is omitted from any of the roles.
        for i, j in itertools.permutations(range(n), 2):
            choice = action(policy, gains[i], gains[j])
            for k, delta in enumerate(gains):
                if k == i or k == j:
                    continue
                counts[choice, k] += 1
                if (delta > 0 and choice != "accept") or (delta < 0 and choice == "accept"):
                    wrong[k] += 1
                    lost[i][k] += 1
                    lost[j][k] += 1
                    lost[k][k] += 1
        for (choice, k), count in counts.items():
            actions[choice] += count
            events[verdict(choice, gains[k])] += count
        costs = list(map(abs, gains))
        totals.append(math.sumprod(costs, wrong))
        for omitted, vector in enumerate(lost):
            contributions[omitted].append(math.sumprod(costs, [x - y for x, y in zip(wrong, vector)]))
    comparisons = m * (m - 1)
    require(sum(events.values()) == comparisons * math.perm(n, 3), "Bad panel count")
    regret = [math.fsum(totals) / (comparisons * math.perm(n, 3))]
    regret.extend(math.fsum(v) / (comparisons * math.perm(n - 1, 3)) for v in contributions)
    return dict(regret=regret, actions=dict(actions), events=dict(events))


def deletes(values):
    return [mean(values)] + [mean(values[:i] + values[i+1:]) for i in range(len(values))]


@lru_cache(None)
def quantile(tests):
    """Two-sided 5% t critical value for df=5 by inverting its angular integral."""
    lo, hi = 0.0, math.pi / 2
    for _ in range(60):
        angle = (lo + hi) / 2
        area = (angle + 2 * math.sin(2 * angle) / 3 + math.sin(4 * angle) / 12) / math.pi
        if area < .5 - .025 / tests:
            lo = angle
        else:
            hi = angle
    return math.sqrt(5) * math.tan((lo + hi) / 2)


def uncertainty(rows, simultaneous=False):
    require(len(rows) == 6 and len(rows[0]) >= 7, "Unexpected degrees of freedom")
    by_chain = [100 * r[0] for r in rows]
    point = mean(by_chain)
    omitted = [100 * mean(v) for v in list(zip(*rows, strict=True))[1:]]
    center = mean(omitted)
    var_f = math.fsum((x - center) ** 2 for x in omitted) * (1 - 1 / len(omitted))
    var_c = math.fsum((x - point) ** 2 for x in by_chain) / 30
    se = math.sqrt(var_f + var_c)
    result = dict(pp=point, family_se=math.sqrt(var_f), chain_se=math.sqrt(var_c), se=se,
                  leave_family=[min(omitted), max(omitted)], by_chain=by_chain)
    for name, tests in (("ci95", 1), ("simultaneous", 6)):
        if tests == 1 or simultaneous:
            radius = se * quantile(tests)
            result[name] = [point - radius, point + radius]
    return result


def difference(first, second, sign):
    return [[sign * (x - y) for x, y in zip(a, b, strict=True)] for a, b in zip(first, second, strict=True)]


def estimates(series, comparator):
    trajectories, contrasts = {}, {}
    for kind, values in series.items():
        direction = -1 if kind == "regret" else 1
        trajectories[kind] = {}
        for arm in ARMS:
            path = [values[arm, g] for g in range(5)]
            trajectories[kind][arm] = [uncertainty(v) for v in path]
            for g in range(1, 5):
                step = difference(path[g], path[g - 1], direction)
                contrasts[f"{kind}_{arm}_G{g}_increment"] = uncertainty(step)
            first = difference(path[2], path[0], direction)
            last = difference(path[4], path[2], direction)
            contrasts[f"{kind}_{arm}_late_minus_early"] = uncertainty(difference(last, first, 1))
        targets = {"G0": values["feedback", 0], "masked": values["masked", 4]}
        if kind != "regret":
            targets.update(fixed=values["fixed", 4], reference=[comparator] * 6)
        for name, other in targets.items():
            contrast = difference(values["feedback", 4], other, direction)
            contrasts[f"{kind}_vs_{name}"] = uncertainty(contrast, kind != "candidate")
    return trajectories, contrasts


def analyze(blocks, histories):
    test = blocks["test"]
    development = [r for key, entries in blocks.items() if key != "test" for r in entries]
    controls = policies()
    scores = {k: recall(development, p) for k, p in controls.items()}
    best = max(LIBRARY, key=scores.get)
    families = sorted({r.family for r in test})
    matrix = list(zip(*(family_scores(test, p).values() for p in controls.values()), strict=True))
    recall_rows, panels, cache = [], [], {}

    def evaluate(c, arm, g, kind, policy):
        for r in test:
            hits = r.hits(policy)
            recall_rows.append(dict(chain=c, arm=arm, gen=g, kind=kind, review=r.name, family=r.family,
                                    budget=r.budget, target=r.target, pilot=r.pilot, hits=hits, missed=r.target-hits))
        return deletes(list(family_scores(test, policy).values()))

    def assess(c, arm, g, policy):
        key = json.dumps(policy, sort_keys=True)
        if key not in cache:
            cache[key] = enumerate_panel(matrix, policy)
        panels.append(dict(chain=c, arm=arm, gen=g, rule=policy, **cache[key]))
        return cache[key]["regret"]

    references = {}
    for name, plan in dict(controls, static="static", bm25="bm25").items():
        vector = evaluate(0, name, 0, "reference", plan)
        if name == best:
            comparator = vector
        references[name] = dict(recall=vector[0], missed=sum(r.target - r.hits(plan) for r in test))
    passive = {name: assess(0, name, 0, name)[0] for name in ("reject", "accept")}
    series = {kind: defaultdict(list) for kind in ("active", "candidate", "regret")}
    for arm, c in itertools.product(ARMS, CHAINS):
        history = histories[arm, c]
        for g in range(5):
            record = history[g-1] if g else {}
            active = record.get("active", FOUNDER)
            candidate = record.get("proposal") or active
            for kind, p in (("active", active), ("candidate", candidate)):
                series[kind][arm, g].append(evaluate(c, arm, g, kind, p))
            series["regret"][arm, g].append(assess(c, arm, g, record.get("next_rule", rule(FOUNDER))))
    trajectories, contrasts = estimates(series, comparator)
    summary = dict(families=families, n=len(test), total=sum(r.target for r in test),
                   pilot=sum(r.pilot for r in test), budget=sum(r.budget for r in test),
                   reference=references, development=scores, selected=best, passive=passive,
                   trajectories=trajectories, contrasts=contrasts)
    return summary, recall_rows, panels, len(cache)


def inputs(folder):
    """Validate the seal before reading any study rankings or call contents."""
    for name in ("locked.json", "results.json"):
        path = folder / name
        require(path.is_file() and not path.is_symlink(), f"Requires existing {name}")
    require(not (folder / ".screen-resume").exists(), "Concurrent collection")
    lock = decode((folder / "locked.json").read_bytes())
    dispatch_bytes = (folder / "dispatch.json").read_bytes()
    require(lock["dispatch"] == sha(dispatch_bytes), "Dispatch modified")
    dispatch = decode(dispatch_bytes)
    slots = {slot(c, arm, g) for c in CHAINS for arm in ARMS for g in range(1, 5)}
    require(set(lock["calls"]) == set(dispatch["order"]) == slots and len(dispatch["order"]) == 60,
            "Unexpected call allocation")
    require((dispatch["requested"], dispatch["effort"], dispatch["timeout"]) == ("gpt-6.3-astra", "ultra", 360),
            "Changed dispatch profile")
    call_folder = folder / "calls"
    require(not call_folder.is_symlink(), "Linked calls directory")
    local = list(call_folder.iterdir())
    require({item.name for item in local} == {s + ".json" for s in slots}
            and all(item.is_file() and not item.is_symlink() for item in local), "Pending or unexpected files")
    receipts = {}
    templates = set()
    for key in sorted(slots):
        raw = (call_folder / (key + ".json")).read_bytes()
        require(sha(raw) == lock["calls"][key], f"Broken receipt hash {key}")
        row = decode(raw)
        require(row["id"] == key and row["requested"] == dispatch["requested"] and row["effort"] == "ultra",
                f"Bad request profile {key}")
        require(sha(row["prompt"].encode()) == row["prompt_sha256"], f"Broken prompt hash {key}")
        templates.add(row["prompt"].rsplit("\n", 1)[0])
        if isinstance(row.get("raw"), str):
            require(sha(row["raw"].encode()) == row["answer_sha256"], f"Broken answer hash {key}")
        if row.get("total_tokens") is not None:
            require(all(type(row.get(k)) is int and row[k] >= 0 for k in ("input_tokens", "output_tokens", "total_tokens"))
                    and row["input_tokens"] + row["output_tokens"] == row["total_tokens"], f"Bad token sum {key}")
        receipts[key] = row
    require(len(templates) == 1, "Inconsistent base prompts")
    metadata = {}
    for name in ("PROTOCOL.md", "corpus.json", "rankings.json"):
        raw = (folder / name).read_bytes()
        require(sha(raw.replace(b"\r\n", b"\n")) == dispatch["files"][name], f"Changed {name}")
        if name.endswith(".json"):
            metadata[name] = decode(raw)
    reviews = metadata["corpus.json"]["reviews"]
    hashes = metadata["rankings.json"]
    require(set(hashes) == {k for k, v in reviews.items() if v["status"] == "use"}, "Unexpected review inventory")
    blocks = defaultdict(list)
    family_block, work_family = {}, {}
    for name in sorted(hashes):
        require(name and name not in (".", "..") and not any(c in name for c in "/\\:"), "Invalid pool key")
        info = reviews[name]
        path = folder / "rankings" / (name + ".csv")
        require(not path.is_symlink(), "Linked ranking file")
        raw = path.read_bytes()
        require(sha(raw) == hashes[name], f"Changed ranks in {name}")
        review = Pool(name, info, raw)
        block = info["group"]
        require(family_block.setdefault(review.family, block) == block, "Family crosses blocks")
        for work in review.work:
            require(work_family.setdefault(work, review.family) == review.family, "Article crosses families")
        blocks[block].append(review)
    require(set(blocks) == {"test"} | {f"g{i}-{k}" for i in range(1, 5) for k in PHASES}, "Missing blocks")
    return receipts, blocks


USAGE = ("id requested effort actual_model version started finished seconds input_tokens cached_input_tokens "
         "output_tokens reasoning_output_tokens total_tokens cost_usd reconnections https_retry exit error").split()


def compare_csv(path, expected):
    keys = sorted(expected[0])
    with path.open(encoding="utf8", newline="") as f:
        rows = csv.DictReader(f)
        require(sorted(rows.fieldnames or []) == keys, f"{path.name}: header")
        observed = Counter()
        for row in rows:
            require(None not in row and None not in row.values(), f"{path.name}: malformed row")
            observed[tuple(row[k] for k in keys)] += 1
    wanted = Counter(tuple("" if r[k] is None else str(r[k]) for k in keys) for r in expected)
    require(wanted == observed, f"Row mismatch in {path.name}")


def verify(folder):
    receipts, blocks = inputs(folder)
    histories, decisions = reconstruct(receipts, blocks)
    errors = {"decisions": compare(decisions, decode((folder / "decisions.json").read_bytes()), "decisions")}
    usage = []
    for row in receipts.values():
        record = {k: row.get(k) for k in USAGE}
        record["error"] = parse_call(row)[1]
        usage.append(record)
    compare_csv(folder / "usage.csv", usage)
    summary, records, panels, n_rules = analyze(blocks, histories)
    compare_csv(folder / "recall.csv", records)
    observed = decode((folder / "panel.json").read_bytes())
    for row in observed:
        # The tabulator can emit zero-frequency categories for impossible role assignments.
        row["events"] = {k: v for k, v in row["events"].items() if v != 0}
    errors["panel"] = compare(panels, observed, "panel")
    errors["results"] = compare(summary, decode((folder / "results.json").read_bytes()))
    n = len(summary["families"])
    return {
        "physical_calls": len(receipts), "decisions": len(decisions),
        "errors": dict(Counter(r["error"] for r in usage if r["error"])),
        "reported_tokens": sum(r["total_tokens"] or 0 for r in usage),
        "missing_token_totals": sum(r["total_tokens"] is None for r in usage),
        "test_reviews": summary["n"], "test_families": n, "recall_rows": len(records),
        "policy_panels": len(panels), "distinct_rules": n_rules,
        "ordered_comparisons_per_rule": 42 * math.perm(n, 3),
        "contrasts": len(summary["contrasts"]), "max_abs_error": errors,
        "boundary": "Recorded responses and ranks through the five analysis files. No raw-text reconstruction, "
                    "provider authentication, model reasoning, chronology or independent billing verification.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, default=STUDY)
    print(json.dumps(verify(parser.parse_args().study), indent=2))
