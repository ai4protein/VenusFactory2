"""Independent numerical audit of a sealed five-round memory study.

Uses the Python standard library only. Reads aggregate input rows, never article
text or providers. The checks establish consistency with the archived records.
They cannot authenticate the requests, service billing or source annotations.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime
from fractions import Fraction
from hashlib import sha256
from heapq import nlargest
from itertools import combinations, permutations, product
import json
from math import atan, fsum, isfinite, pi, sin, sqrt
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
STUDY = "docs/rsi/decision-memory"
INPUTS = (
    *(f"{STUDY}/{name}" for name in ("PROTOCOL.md", "exclusions.json", "development.json", "inventory.json")),
    *(f"scripts/evidence_lab/{s}.py" for s in (
        "run_memory", "memory_panel", "memory_development", "fetch_relish", "attribution_corpus",
        "relish_corpus", "relish_exclusions", "score_memory", "evaluate_memory", "run_attribution", "run_feedback")),
    *(f"src/agent/scientist/evidence_lab/{s}.py" for s in ("decision_memory", "feedback_attribution", "screening")),
    *(f"src/agent/scientist/literature_fallback/{s}.py" for s in ("desktop", "accounting")),
)
PREFIX = "35bf6478f8dca23aefc57823ae8851fe0aac3e30807773c5da6317611d97e0bc"
ARMS = ("record", "replay", "permuted", "state", "empirical")
CHAIN = range(1, 7)
ROUNDS = range(1, 6)
MODEL = "gpt-6.3-astra"
CELLS = tuple(a+b for a, b in product("-0+", repeat=2))
TOKENS = ("total_tokens", "input_tokens", "output_tokens", "cached_input_tokens", "reasoning_output_tokens")
USAGE = ("version", "seconds", *TOKENS, "reconnections", "https_retry")
INITIAL = dict(gate=-10001, carry=50, cuts=[0]*9)
METHODS = ["bm25", "coverage", "trigram", "tfidf", "jaccard"]
OPTIONS = [[1]*5] + [[int(i in selected) for i in range(5)] for k in (1, 2)
                     for selected in combinations(range(5), k)]


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def digest(value):
    return sha256(value.encode() if isinstance(value, str) else value).hexdigest()


def content(path):
    check(path.is_file() and not path.is_symlink() and path.resolve() == path.absolute(),
          "Missing or indirect file "+path.name)
    return path.read_bytes().replace(b"\r\n", b"\n")


def _distinct(items):
    obj = dict(items)
    check(len(obj) == len(items), "Duplicate key")
    return obj


def _invalid(number):
    raise ValueError("Non-finite number")


def loads(data):
    return json.loads(data, object_pairs_hook=_distinct, parse_constant=_invalid)


def compare(expected, actual, label):
    """No numerical tolerance for counts, decisions, program values or hashes."""
    if type(expected) is dict:
        check(type(actual) is dict and actual.keys() == expected.keys(), label+" keys")
        return max((compare(v, actual[k], f"{label}.{k}") for k, v in expected.items()), default=0.)
    if type(expected) is list:
        check(type(actual) is list and len(actual) == len(expected), label+" shape")
        return max((compare(v, actual[j], f"{label}[{j}]") for j, v in enumerate(expected)), default=0.)
    if type(expected) is float:
        check(type(actual) in (int, float) and abs(expected-actual) <= 1e-10, label+" tolerance")
        return abs(expected-actual)
    check(type(actual) is type(expected) and actual == expected, label+" differs")
    return 0.


def sequence():
    for g in ROUNDS:
        for c in CHAIN:
            for j in range(1 if g == 1 else 4):
                a = "shared" if g == 1 else ARMS[(g+c+j) % 4]
                yield g, c, a, f"g{g}-c{c}-{a}"


def accounting(records):
    for r in records:
        for k in TOKENS:
            v = r.get(k)
            check(v is None or type(v) is int and 0 <= v < 2**64, "Token counter "+k)
        a, b = r["input_tokens"], r["output_tokens"]
        check(r["total_tokens"] == (a+b if None not in (a, b) else None), "Incorrect token total")
        for parent, key in ((a, "cached_input_tokens"), (b, "reasoning_output_tokens")):
            check(parent is None or r.get(key) is None or r[key] <= parent, "Impossible sub-counter")
    result = dict(attempts=len(records), request_errors=sum(bool(x.get("error")) for x in records))
    for k in TOKENS:
        known = [x[k] for x in records if x.get(k) is not None]
        result[k] = dict(known=sum(known) if known else None, unknown=len(records)-len(known))
    return result


def decode(text):
    message = loads(text)
    check(type(message) is dict and set(message) == {"hypothesis", "rationale", "falsifier", "program"}
          and all(type(x) is str and x.strip() for x in message.values()), "Invalid response")
    rule = loads(message["program"])
    check(type(rule) is dict and set(rule) == {"gate", "carry", "weights", "cuts"}, "Invalid program fields")
    weights = rule.pop("weights")
    check(type(weights) is list and len(weights) == 5 and any(weights)
          and all(type(x) is int and 0 <= x <= 100 for x in weights), "Invalid weights")
    check(type(rule["carry"]) is int and 0 <= rule["carry"] <= 100 and type(rule["cuts"]) is list
          and len(rule["cuts"]) == 9 and all(type(x) is int and -10001 <= x <= 10000
                                            for x in [rule["gate"], *rule["cuts"]]), "Invalid cut")
    return dict(rule=rule, weights=weights)


def audit_slot(receipt, name, context):
    r = receipt
    check(r["id"] == name and r["requested"] == MODEL and r["effort"] == "ultra", "Slot "+name)
    prefix, sep, suffix = r["prompt"].rpartition("\n")
    check(digest(prefix+sep) == PREFIX and r["prompt_sha256"] == digest(r["prompt"]), name+" prompt")
    check(json.dumps(context, sort_keys=True, separators=(",", ":")) == suffix, name+" history")
    raw, error = r.get("raw"), r.get("error")
    if isinstance(raw, str):
        check(r.get("answer_sha256") == digest(raw), name+" answer")
        check((len(raw) > 8000) == (error == "oversize_response"), "Response length")
    else:
        check(error and not r.get("answer_sha256"), name+" missing answer")
    for k in ("started", "finished"):
        check(datetime.fromisoformat(r[k]).tzinfo is not None, name+" timestamp")
    check(type(r["seconds"]) in (float, int) and isfinite(r["seconds"]) and r["seconds"] >= 0, "Elapsed")
    check(type(r.get("reconnections", 0)) is int and r.get("reconnections", 0) >= 0, "Reconnect count")
    check(type(r.get("https_retry", False)) is bool, "Retry indicator")
    if error:
        check(type(error) is str and error.strip(), "Missing failure type")
        return None, error
    check(r.get("exit", 0) == 0 and not r.get("model_unavailable"), "Unreported execution failure")
    try:
        return decode(raw), None
    except (TypeError, ValueError, RecursionError):
        return None, "invalid_program"


class Scores:
    """Integer credit from the ten highest-scoring rows in each topic."""
    def __init__(self, rows, expert=False, strict=False):
        self.expert = expert
        self.topics = defaultdict(list)
        self.cache = {}
        ids = set()
        for row in rows:
            q, family, items = row["topic"], row["family"], row["items"]
            check(type(q) is str and q and q not in ids and type(family) is str and family, "Topic identity")
            ids.add(q)
            n = len(items)
            check((20 <= n <= 60) if expert else n == 200, "Pool length")
            for item in items:
                check(len(item) == (7 if expert else 6) and all(type(x) is int for x in item), "Item shape")
                check((0 <= item[6] <= item[5] <= 10000) if expert else (0 <= item[5] <= 10000), "Credit")
            for i in range(5):
                check({r[i] for r in items} == set(range(1, n+1)), "Invalid rank column")
            self.topics[family].append([(*(1_000_000_000 // (60+r) for r in v[:5]),
                                        v[6 if strict else 5]) for v in items])
        check(ids, "Empty pool")

    def get(self, family, weights):
        key = family, tuple(weights)
        if key not in self.cache:
            # nlargest preserves input order among equal keys.
            used = [(i, w) for i, w in enumerate(weights) if w]
            total = 0
            for rows in self.topics[family]:
                top = nlargest(10, rows, key=lambda item: sum(item[i]*w for i, w in used))
                if self.expert:
                    total += sum(r[-1] for r in top)
                else:
                    ids = set(r[-1] for r in top if r[-1] > 0)
                    total += len(ids)*10000
            self.cache[key] = round(Fraction(total, 10 * len(self.topics[family])))
        return self.cache[key]


def split(names, label):
    ordered = sorted(names, key=lambda f: digest(f"vf-memory|{label}|{f}"))
    k = len(ordered)//3
    return [ordered[i:i+3] for i in range(0, 3*k, 3)], ordered[3*k:]


def design(scores):
    ids = sorted(scores.topics, key=lambda f: digest("vf-anchor|"+f))
    check(len(ids) == 570, "Expected 570 training families")
    reserve = ids[:60]
    totals = [sum(scores.get(f, w) for f in reserve) for w in OPTIONS]
    anchor = OPTIONS[totals.index(max(totals))]
    return dict(anchor=anchor, menu=[w for w in OPTIONS if w != anchor], calibration=reserve,
                reference_means=[s/60 for s in totals], trios={str(c): split(ids[60:], c)[0] for c in CHAIN})


def trials(scores, plan, names):
    relative = []
    for f in names:
        base = scores.get(f, plan["anchor"])
        relative.append([scores.get(f, w)-base for w in plan["menu"]])
    by_candidate = list(zip(*relative, strict=True))
    return [[(v[i], v[j], v[k]) for v in by_candidate] for i, j, k in permutations(range(3))]


def partition(scores, plan, c):
    names = [[] for _ in range(15)]
    blocks = [[] for _ in range(15)]
    for index, trio in enumerate(plan["trios"][str(c)]):
        names[index % 15].extend(trio)
        blocks[index % 15].extend(trials(scores, plan, trio))
    return names, blocks


def sign(x):
    return "-" if x < 0 else "+" if x > 0 else "0"


def choice(rule, x, y):
    if x <= rule["gate"]:
        return "reject"
    surplus = 100*(y-rule["cuts"][CELLS.index(sign(x)+sign(y))]) + rule["carry"]*(x-y)
    return "accept" if surplus > 0 else "rollback"


def cost(action, z):
    if action == "accept":
        return max(-z, 0)
    return max(z, 0)


def effect(rule, x, y, z):
    a = choice(rule, x, y)
    return dict(gains=[x, y, z], action=a, cost=cost(a, z))


def empirical(blocks, plan):
    sums = dict.fromkeys(CELLS, 0)
    scores = [0]*len(plan["menu"])
    for block in blocks:
        for line in block:
            for j, (x, y, z) in enumerate(line):
                sums[sign(x)+sign(y)] += z
                scores[j] += z
    cuts = [0 if not s else 10000 if s < 0 else -10001 for s in sums.values()]
    w = plan["anchor"] if max(scores) <= 0 else plan["menu"][scores.index(max(scores))]
    return dict(rule=dict(INITIAL, cuts=cuts), weights=w)


def shuffle(sequence, label):
    return [s for key, s in sorted((digest(f"vf-memory|null|{label}|{i}"), s) for i, s in enumerate(sequence))]


def recall(path, blocks, chain, mode, plan):
    if mode == "state" or not path:
        return {}
    live = path[-1]["after"]["rule"]
    table = {k: [0]*7 for k in CELLS}
    totals = [0]*len(plan["menu"])
    count = 0
    events = []
    fields = ("rank", "upgrade", "anchor_check")
    delayed = {k: [s[k]["gains"][-1] for s in path if s["proposal"] is not None] for k in fields}
    if mode == "permuted":
        delayed = {k: shuffle(a, f"{chain}|{k}|{len(path)}") for k, a in delayed.items()}
    valid = 0
    for i, record in enumerate(path):
        rule = live if mode == "replay" else record["before"]["rule"]
        for b in range(3*i, 3*i+3):
            for j, comparisons in enumerate(blocks[b]):
                count += 1
                outcomes = [v[2] for v in comparisons]
                if mode == "permuted":
                    outcomes = shuffle(outcomes, f"{chain}|{b}|{j}")
                for index, ((x, y, _), z) in enumerate(zip(comparisons, outcomes, strict=True)):
                    act = choice(rule, x, y)
                    totals[index] += z
                    bucket = table[sign(x)+sign(y)]
                    for column, v in enumerate((1, x, y, z)):
                        bucket[column] += v
                    bucket[{"reject": 4, "rollback": 5, "accept": 6}[act]] += cost(act, z)
        if record["proposal"] is None:
            events.append(dict(round=i+1, failed=True))
        else:
            note = dict(round=i+1, proposed=record["proposal"])
            for field in fields:
                x, y, _ = record[field]["gains"]
                note[field] = effect(rule, x, y, delayed[field][valid])
            valid += 1
            events.append(note)
    return dict(by_sign=table, menu_gain=[round(Fraction(x, count)) for x in totals], decisions=events)


def step(scores, before, proposal, failure, names, blocks, anchor):
    result = dict(before=before, proposal=proposal, error=failure, after=before)
    if failure:
        return result
    current = before["rule"]

    def assess(left, right):
        return effect(current, *(round(Fraction(sum(scores.get(f, right)-scores.get(f, left) for f in ids),
                                               len(ids))) for ids in names))

    fallback = assess(before["weights"], anchor)
    retained = anchor if fallback["action"] == "accept" else before["weights"]
    rank = assess(retained, proposal["weights"])
    gains = []
    for block in blocks:
        change = sum(cost(choice(current, x, y), z) - cost(choice(proposal["rule"], x, y), z)
                     for line in block for x, y, z in line)
        gains.append(round(Fraction(change, sum(map(len, block)))))
    upgrade = effect(current, *gains)
    after = dict(rule=proposal["rule"] if upgrade["action"] == "accept" else current,
                 weights=proposal["weights"] if rank["action"] == "accept" else retained)
    return dict(result, after=after, rank=rank, upgrade=upgrade, anchor_check=fallback)


def histories(scores, plan, attempts):
    paths, usage = {}, {}
    for c in CHAIN:
        names, blocks = partition(scores, plan, c)
        for arm in ARMS:
            path = []
            current = dict(rule=INITIAL, weights=plan["anchor"])
            for g in ROUNDS:
                start = 3*(g-1)
                if arm == "empirical":
                    slot, error = None, None
                    candidate = empirical(blocks[:start], plan)
                else:
                    suffix = "shared" if g == 1 else arm
                    slot = f"g{g}-c{c}-{suffix}"
                    context = dict(chain=c, generation=g, incumbent=current, anchor=plan["anchor"],
                                   menu=plan["menu"], history=recall(path, blocks, c, arm, plan))
                    receipt = attempts[slot]
                    candidate, error = audit_slot(receipt, slot, context)
                    usage[slot] = {k: receipt.get(k) for k in USAGE}
                    usage[slot]["error"] = error
                event = step(scores, current, candidate, error, names[start:start+3],
                             blocks[start:start+3], plan["anchor"])
                current = event["after"]
                path.append(dict(event, slot=slot))
            paths[f"{c}-{arm}"] = path
    return dict(histories=paths, usage=usage)


def critical_t():
    """Integrate the t(5) density after substituting t = sqrt(5) cot(theta)."""
    lo, hi = 0., 12.
    for _ in range(60):
        x = (lo+hi)/2
        theta = atan(sqrt(5)/x)
        tail = (3*theta/8-sin(2*theta)/4+sin(4*theta)/32) / (3*pi/8)
        if tail > .05/16:
            lo = x
        else:
            hi = x
    return hi


def avg(values):
    return fsum(values)/len(values)


def contrast(matrix, critical):
    # Directly omit each group of observations once and compute the jackknife
    # variance of the resulting means on each margin.
    means = [avg(row) for row in matrix]
    triple_means = [avg(column) for column in zip(*matrix, strict=True)]

    def margin(group):
        n = len(group)
        rep = [avg(group[:i]+group[i+1:]) for i in range(n)]
        middle = avg(rep)
        v = (n-1)/n*fsum((x-middle)**2 for x in rep)
        return sqrt(v), [min(rep), max(rep)]

    chain_se, chain_limits = margin(means)
    triple_se, triple_limits = margin(triple_means)
    se = sqrt(chain_se**2+triple_se**2)
    cell = [v for row in matrix for v in row]
    point = avg(cell)
    signs = Counter(sign(x) for x in cell)
    return dict(pp=point, chain_se=chain_se, triple_se=triple_se, se=se, by_chain=means,
                adjusted=[point-critical*se, point+critical*se], leave_chain=chain_limits,
                leave_triple=triple_limits, paired=dict(wins=signs["+"], losses=signs["-"], ties=signs["0"]))


def paired(risk, quality):
    """Reconstruct each requested comparison by summing signed cell contributions."""
    n = len(risk["record", 1][0])
    arms = {}
    for a in ARMS:
        arms[a] = {}
        for table, name, direction in ((risk, "risk", -1), (quality, "quality", 1)):
            traj = [avg([v for c in CHAIN for v in table[a, c][g]]) for g in range(6)]
            arms[a][name] = dict(trajectory=traj, g0_to_g5_pp=direction*(traj[-1]-traj[0]),
                                 adjacent_gain_pp=[direction*(traj[g]-traj[g-1]) for g in ROUNDS])

    def difference(table, *terms):
        return [[fsum(m*table[a, c][g][i] for m, a, g in terms) for i in range(n)] for c in CHAIN]

    gains = {"risk_"+a: difference(risk, (1, a, 5), (-1, "record", 5)) for a in ARMS[1:]}
    gains.update(
        risk_g1=difference(risk, (1, "record", 1), (-1, "record", 5)),
        acceleration=difference(risk, (-1, "record", 1), (2, "record", 3), (-1, "record", 5)),
        quality_state=difference(quality, (1, "record", 5), (-1, "state", 5)),
        quality_g1=difference(quality, (1, "record", 5), (-1, "record", 1)))
    crit = critical_t()
    same = [[a, b] for a, b in combinations(gains, 2) if gains[a] == gains[b]]
    return dict(panel=dict(chains=6, triples=n, familywise_alpha=.05, critical_t=crit, df=5, comparisons=8),
                arms=arms, contrasts={k: contrast(x, crit) for k, x in gains.items()},
                coincident_contrasts=same,
                warning="Controls can coincide. Identical paired effects are not independent "
                        "replications. Counts reuse paths and triples.")


def external(scores, plan, paths):
    trios, remainder = split(scores.topics, "external")
    n = len(trios)
    check(n >= 10, "Too few held-out triples")
    changes = [[item for group in trials(scores, plan, f) for item in group] for f in trios]
    positive = sum(max(z for _, _, z in pool) > 0 for pool in changes)
    negative = sum(min(z for _, _, z in pool) < 0 for pool in changes)
    risk_cache, utility_cache = {}, {}

    def loss_sums(rule):
        key = rule["gate"], rule["carry"], *rule["cuts"]
        if key not in risk_cache:
            risk_cache[key] = [sum(cost(choice(rule, x, y), z) for x, y, z in pool) for pool in changes]
        return risk_cache[key]

    def quality_sums(weights):
        key = tuple(weights)
        if key not in utility_cache:
            utility_cache[key] = [sum(scores.get(f, key) for f in trio) for trio in trios]
        return utility_cache[key]

    anchor = plan["anchor"]
    opportunities = len(changes[0])*100
    risk, quality, alternatives = {}, {}, {}
    for arm, c in product(ARMS, CHAIN):
        tag = f"{c}-{arm}"
        decisions = paths[tag]
        sequence = [decisions[0]["before"]] + [row["after"] for row in decisions]
        risk[arm, c] = [[v/opportunities for v in loss_sums(x["rule"])] for x in sequence]
        quality[arm, c] = [[v/300 for v in quality_sums(x["weights"])] for x in sequence]
        alternatives[tag] = []
        for r in decisions:
            alt = dict(error=r["error"])
            if not r["error"]:
                before, proposed = r["before"], r["proposal"]
                parent = anchor if r["anchor_check"]["action"] == "accept" else before["weights"]
                alt.update(
                    rule_decision=r["upgrade"]["action"], rank_decision=r["rank"]["action"],
                    return_decision=r["anchor_check"]["action"],
                    rule_gain=(sum(loss_sums(before["rule"]))-sum(loss_sums(proposed["rule"])))/(opportunities*n),
                    rank_gain=(sum(quality_sums(proposed["weights"]))-sum(quality_sums(parent)))/(300*n),
                    return_gain=(sum(quality_sums(anchor))-sum(quality_sums(before["weights"])))/(300*n))
            alternatives[tag].append(alt)
    stats = paired(risk, quality)
    largest = max(scores.topics, key=lambda f: (len(scores.topics[f]), f))
    hold = next((i for i, trio in enumerate(trios) if largest in trio), None)
    deleted = {}
    if hold is not None and n > 10:
        def drop(table):
            return {k: [line[:hold]+line[hold+1:] for line in matrix] for k, matrix in table.items()}
        deleted = {k: v["pp"] for k, v in paired(drop(risk), drop(quality))["contrasts"].items()}
    return dict(triples=trios, omitted=remainder,
                support=dict(beneficial=positive, harmful=negative, support=min(positive, negative) >= 10),
                fixed=[dict(weights=w, utility=sum(quality_sums(w))/(300*n)) for w in OPTIONS],
                largest=dict(size=len(scores.topics[largest]), triple=hold, removed=deleted),
                results=stats, alternatives=alternatives)


def inventory(rows, expected):
    counts = Counter(row["family"] for row in rows)
    sizes = Counter(len(r["items"]) for r in rows)
    check(all(type(r["annotators"]) is int and r["annotators"] >= 1 for r in rows), "Annotators")
    measured = dict(topics=len(rows), families=len(counts), methods=METHODS,
                    candidates=sum(k*v for k, v in sizes.items()),
                    pool_sizes={str(k): v for k, v in sizes.items()},
                    largest=sorted(counts.values(), reverse=True)[:10],
                    retained_responses=sum(r["annotators"] for r in rows),
                    repeated_seeds=sum(r["annotators"] > 1 for r in rows))
    compare(measured, {k: expected[k] for k in measured}, "Inventory")


def verify(root=ROOT):
    base = root/STUDY
    directory = base/"calls"
    names = [name for _, _, _, name in sequence()]
    check(not directory.is_symlink() and {p.name for p in directory.iterdir()} == {n+".json" for n in names},
          "Unsealed or extraneous slot")
    files = {name: content(directory/(name+".json")) for name in names}
    dispatch = content(base/"dispatch.json")
    seal = content(base/"locked.json")
    compare(dict(dispatch=digest(dispatch), receipts={k: digest(b) for k, b in files.items()}),
            loads(seal), "Lock")
    inputs = {name: content(root/name) for name in INPUTS}
    train = loads(inputs[f"{STUDY}/development.json"])
    check(train["methods"] == METHODS and len(train["rows"]) == 673, "Training source")
    scores = Scores(train["rows"])
    plan = design(scores)
    compare(dict(sha={k: digest(v) for k, v in inputs.items()}, design=plan, slots=names,
                 requested=MODEL, effort="ultra", timeout=360, max_chars=8000), loads(dispatch), "Dispatch")
    raw = {name: loads(b) for name, b in files.items()}
    totals = accounting(list(raw.values()))
    usage = {a: accounting([v for name, v in raw.items() if name.endswith("-"+a)]) for a in ("shared", *ARMS[:4])}
    decisions = histories(scores, plan, raw)
    compare(decisions, loads(content(base/"decisions.json")), "Decisions")
    failures = {k: v["error"] for k, v in decisions["usage"].items() if v["error"]}
    external_data = content(base/"transfer.json")
    transfer = loads(external_data)
    compare(loads(inputs[f"{STUDY}/inventory.json"]), transfer["meta"], "Inventory match")
    inventory(transfer["rows"], transfer["meta"])
    results = dict(transfer=digest(external_data))
    for label in ("graded", "strict"):
        panel = Scores(transfer["rows"], expert=True, strict=label == "strict")
        results[label] = external(panel, plan, decisions["histories"])
    error = compare(results, loads(content(base/"results.json")), "Evaluation")
    return dict(seal_sha256=digest(seal), transfer_sha256=digest(external_data),
                totals=totals, by_arm=usage, failed_slots=failures,
                verified_transitions=sum(len(path) for path in decisions["histories"].values()),
                triples=len(results["graded"]["triples"]), max_abs_error=error,
                estimates={label: {k: v["pp"] for k, v in results[label]["results"]["contrasts"].items()}
                           for label in ("graded", "strict")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository or offline archive root")
    print(json.dumps(verify(parser.parse_args().root), sort_keys=True, indent=2))
