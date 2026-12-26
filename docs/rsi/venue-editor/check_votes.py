"""Independent scalar replay of all seven arms, without reading files or calling a model.

The caller supplies the offers from a separately authenticated ledger. This audit
checks their application and each prompt, including every previous feedback row.
"""
from collections import Counter
from hashlib import sha256
from itertools import accumulate
import json

import scalar_editor as scalar


ARMS = ("real", "rotated", "same", "repeat", "masked", "hidden", "fixed")
SOURCE = {a: a if a in ("rotated", "masked", "fixed") else "real" for a in ARMS}
DEFAULT = dict(edit=["mul", 0.25, "d"], trial="a", keep=["add", "a", "b"])


def _require(ok, msg):
    if not ok:
        raise ValueError(msg)


def _wire(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _rank(*args):
    return sha256("|".join(map(str, args)).encode()).hexdigest()


def _mean_vote(values):
    # For the 10, 12 or 14 journals per segment, reproduce binary64 summation
    # order before nearest-even rounding. The small synthetic case uses two.
    n = len(values)
    if n < 8:
        total = 0.
        tail = values
    else:
        lanes = values[:8]
        for i in range(8, n - n % 8):
            lanes[i % 8] += values[i]
        a, b, c, d, e, f, g, h = lanes
        total = ((a+b)+(c+d))+((e+f)+(g+h))
        tail = values[n - n % 8:]
    for x in tail:
        total += x
    return round(total/n)


def _differences(before, after, sizes):
    """Equal block weights inside a journal, equal journal weights inside each sixth."""
    values = []
    first = 0
    for count in sizes:
        means = []
        for old, new in zip(before, after):
            total = sum(new[i][3]-old[i][3] for i in range(first, first+count))
            means.append(total/(4*count))
        values.append((means[0]+means[1])/2.)
        first += count
    width = len(sizes)//6
    return [_mean_vote(values[i:i+width]) for i in range(0, len(sizes), width)]


def _table(program, scores, salt, rotate):
    """Accumulate twice the period mean in signed integer units."""
    table = []
    moved = 0
    for target, results in enumerate(scores):
        terminal = [sum(gains[4:]) for _, gains, _, _ in results]
        donor = list(range(len(results)))
        if rotate:
            order = sorted(donor, key=lambda index: _rank("outcome", salt, target, index))
            for pos, index in enumerate(order):
                donor[index] = order[(pos+1) % len(order)]
        buckets = [[0]*9 for _ in range(6)]
        for i, (edits, gains, choice, _) in enumerate(results):
            a, b = sum(gains[:2]), sum(gains[2:4])
            c = terminal[donor[i]]
            moved += int(c != terminal[i])
            if choice == 0:
                change = b + (c if scalar.retain(program, gains[:2], gains[2:4]) else 0)
            else:
                change = c if choice == 1 else -c
            wrong = c < 0 if choice == 2 else c > 0
            sums = buckets[choice*2 + int(a+b > 0)]
            for k, value in enumerate((1, int(wrong), a, b, c, change, *map(abs, edits))):
                sums[k] += value
        for group, sums in enumerate(buckets):
            n, wrong = sums[:2]
            row = [target, "RWA"[group//2], group % 2, n, wrong]
            if n:
                row.extend(round(x/(2*n)/100000, 2) for x in sums[2:6])
                row.extend(round(x/n/10000, 3) for x in sums[6:])
            else:
                row.extend([0]*7)
            table.append(row)
    return table, moved


def _outer(answer, action, delta, masked):
    if action in ("failed", "initial"):
        return None
    b, c = sum(delta[2:4]), sum(delta[4:])
    payoffs = (0, b, b+c)
    regret = max(payoffs) - payoffs["RWA".index(action)]
    if c == 0:
        label = "tie"
    elif c > 0:
        label = {"R": "false_refusal", "W": "false_withdrawal", "A": "none"}[action]
    else:
        label = "false_acceptance" if action == "A" else "none"
    feedback = None if masked else dict(error=label, regret=regret/400000,
                                        terminal=[x/100000 for x in delta[4:]])
    return dict(candidate=answer, early=[x/100000 for x in delta[:4]], audit=feedback)


class _Batch:
    """Hold scalar results for one path and one generation only."""

    def __init__(self, rows, offsets, selected, salt):
        self.rows = rows
        self.sizes = [offsets[i+1]-offsets[i] for i in selected]
        self.indexes = [j for i in selected for j in range(offsets[i], offsets[i+1])]
        self.salt = salt
        self.scores = {}
        self.tables = {}

    def evaluate(self, program):
        key = _wire(program)
        if key not in self.scores:
            self.scores[key] = [[scalar.evaluate(program, data[i]) for i in self.indexes]
                                for data in self.rows]
        return self.scores[key]

    def vote(self, parent, offer, fixed, first):
        if offer is None:
            return parent, "failed", [0]*6
        if first:
            return offer, "initial", [0]*6
        delta = _differences(self.evaluate(parent), self.evaluate(offer), self.sizes)
        judge = DEFAULT if fixed else parent
        decision = scalar.decide(judge, delta[:2], delta[2:4])
        return (offer if decision == 2 else parent), "RWA"[decision], delta

    def table(self, installed, rotate):
        key = (_wire(installed), rotate)
        if key not in self.tables:
            self.tables[key] = _table(installed, self.evaluate(installed), self.salt, rotate)
        return self.tables[key]


def verify(data, plan, head, ledger, prompts):
    """Rebuild all decisions, feedback histories, prompt bytes and shared slots."""
    seed = plan["seed"]
    counts = data["blocks"]
    _require(len(counts) in (60, 120, 180, 240, 300, 360, 420)
             and all(type(x) is int and x > 0 for x in counts), "journal counts")
    offsets = list(accumulate(counts, initial=0))
    rows = [data["statistics"][name] for name in ("adjusted", "title")]
    _require(all(len(group) == offsets[-1] for group in rows), "unmatched block totals")
    history = ledger["history"]
    paths = range(1, 13)
    cells = [(p, a) for p in paths for a in ARMS]
    _require(set(history) == {f"{p}-{a}" for p, a in cells}
             and all(len(h) == 5 for h in history.values()), "wrong history dimensions")
    width = len(counts)//5
    orders = {p: sorted(range(len(counts)), key=lambda i: _rank("order", seed, p, i))
              for p in paths}
    incumbents = dict.fromkeys(cells, DEFAULT)
    notes = {cell: [] for cell in cells}
    reassignments = Counter()
    shared_answers = {}
    report = {}
    total_notes = visible = masked = decisions = 0
    for g in range(1, 6):
        bindings = {}
        for p, arm in sorted(cells, key=lambda x: _rank("jobs", seed, g, *x)):
            row = history[f"{p}-{arm}"][g-1]
            body = dict(incumbent=incumbents[p, SOURCE[arm]], path=p, round=g, previous=notes[p, arm])
            text = head + _wire(body)
            ticket = (text, arm == "repeat" and g != 1)
            slot = bindings.setdefault(ticket, f"g{g}-p{p:02d}-{arm}")
            tag = f"G{g} path {p} {arm}"
            _require(row["slot"] == slot and prompts.get(slot) == text, "prompt or slot: " + tag)
            _require(_wire(row["parent"]) == _wire(body["incumbent"]), "parent: " + tag)
            _require(type(row["reassigned"]) is int and row["reassigned"] == reassignments[p, arm],
                     "reassigned: " + tag)
            answer = _wire(row["child"])
            _require(shared_answers.setdefault(slot, answer) == answer, "shared offer: " + tag)
            _require((row["child"] is None) == bool(ledger["usage"][slot]["error"]),
                     "missing or unexpected offer: " + tag)
            total_notes += len(body["previous"])
            for item in body["previous"]:
                if item["outer"] is not None:
                    masked += int(item["outer"]["audit"] is None)
                    visible += int(item["outer"]["audit"] is not None)
        _require(ledger["order"][g-1] == list(bindings.values()), "dispatch order")
        actions = Counter()
        for p in paths:
            chosen = orders[p][(g-1)*width:g*width]
            batch = _Batch(rows, offsets, chosen, _rank(seed, p, g))
            completed = {}
            for arm in ARMS:
                row = history[f"{p}-{arm}"][g-1]
                parent = incumbents[p, SOURCE[arm]]
                offer = row["child"]
                kept, action, delta = batch.vote(parent, offer, arm == "fixed", g == 1)
                tag = f"G{g} path {p} {arm}"
                _require(_wire(row["differences"]) == _wire(delta), "six differences: " + tag)
                _require(row["action"] == action, "outer action: " + tag)
                _require(_wire(row["installed"]) == _wire(kept), "installation: " + tag)
                completed[arm] = kept, action, delta, offer
                actions[action] += 1
                decisions += int(action in ("R", "W", "A"))
            # Advance all arms together. Single-step comparisons always consult
            # the real lineage, even after installing a different local choice.
            for arm in ARMS:
                kept, action, delta, offer = completed[SOURCE[arm]]
                incumbents[p, arm] = kept
                if g < 5:
                    table, changes = batch.table(kept, arm in ("same", "rotated"))
                    audit = _outer(offer, action, delta, arm in ("masked", "hidden"))
                    notes[p, arm].append(dict(g=g, program=kept, action=action, table=table, outer=audit))
                    reassignments[p, arm] += changes
        report[f"G{g}"] = dict(requests=len(bindings), actions=dict(actions))
    _require(len(ledger["order"]) == 5 and set(prompts) == set(ledger["usage"]) == set(shared_answers),
             "unused or extra requests")
    return dict(verified=True, generations=report, requests=len(shared_answers),
                logical_prompts=len(cells)*5, feedback_entries=total_notes,
                visible_outer=visible, masked_outer=masked, numerical_votes=decisions,
                voted_differences=6*decisions, zero_placeholders=6*(len(cells)*5-decisions))
