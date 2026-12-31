"""A separate arithmetic and stack implementation for readback.

All inputs are JSON-like integers, tuples and canonical polynomial strings.
No interpreter, episode, scorer or array implementation from the primary
procedure is imported here. The checker updates *all* shadow votes eagerly.
"""
from functools import lru_cache
from itertools import combinations_with_replacement
import re


def check(b):
    if not b:
        raise ValueError("independent decision replay")


@lru_cache(maxsize=4096)
def read_terms(text):
    pairs = []
    for term in text.split():
        coefficient, letters = re.fullmatch(r"(-?[0-9]+)([a-z]{0,2})", term).groups()
        pairs.append((int(coefficient), letters.ljust(2, "_")))
    check(1 <= len(pairs) <= 16)
    return tuple(pairs)


def polynomial(text, features):
    terms = read_terms(text)
    values = {**features, "_": 1000}
    return sum(w * values[letters[0]] * values[letters[1]] for w, letters in terms)


def scale(num, base):
    x, tail = divmod(1000 * abs(num), base)
    rounded = min(x + (tail * 2 >= base), 1000)
    return rounded if num >= 0 else -rounded


def direction(n):
    return 0 if not n else 1000 if n > 0 else -1000


def top(scores, budget):
    check(len(scores) in (8, 80))
    positions = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
    return sum(1 << j for j in positions[:budget])


def ordered(weights, vectors):
    check(len(vectors) == 80)
    terms = [(w, ord(x) - 97 if x != "_" else 12, ord(y) - 97 if y != "_" else 12)
             for w, (x, y) in read_terms(weights)]
    return [sum(w * v[i] * v[j] for w, i, j in terms) for x in vectors for v in [(*x, 1000)]]


def fitting_precision(expr, fitted):
    check(len(fitted) == 30)
    hits = sum((top(ordered(expr, v), 16) & truth).bit_count() for v, truth in fitted)
    return scale(hits, 480)


def supervised(vectors, linear, quadratic):
    check(len(linear) == 13 and len(quadratic) == 91)
    first, second = [], []
    for v in vectors:
        v1 = [1000000] + [n * 1000 for n in v]
        v2 = v1 + [x * y for x, y in combinations_with_replacement(v, 2)]
        first.append(sum(x * w for x, w in zip(v1, linear, strict=True)))
        second.append(sum(x * w for x, w in zip(v2, quadratic, strict=True)))
    return top(first, 16), top(second, 16)


def checklist(expr, known, mask, bias):
    scores = ordered(expr, known)
    records, hits = [], []
    for offset in range(0, 80, 8):
        chosen = top(scores[offset:offset + 8], 2)
        records.append(chosen)
        hits.append(sum((mask >> (offset + x)) & 1 for x in range(8) if (chosen >> x) & 1))
    return bias, tuple(records), tuple(hits)


def first_max(values, block=False):
    best = 0
    for j in (1, 2):
        if values[j] is not None and values[j] > values[best] and not (block and j == 2):
            best = j
    return best


def views(turn, ranks, sheets, masked):
    k = 2 * turn - 2

    def values(index, item):
        return tuple(None if n is None else (sheets[n][index] if item is None else sheets[n][index][item])
                     for n in ranks)

    now, fit = values(2, k), values(0, None)
    masks = values(1, k)
    overlap = tuple(None if v is None else (masks[0] & v).bit_count() for v in masks)
    past = () if masked else tuple(values(2, j) for j in range(1, k, 2))
    active = {}
    for slot in (1, 2):
        if ranks[slot] is None:
            continue
        rival = 3 - slot
        diff, gap = now[slot] - now[0], fit[slot] - fit[0]
        seen = [p[slot] - p[0] for p in past]
        has = ranks[rival] is not None
        n = max(1, len(seen))
        active[slot] = dict(g=500 * diff, s=direction(diff), b=500 * now[0],
                            f=max(-1000, min(1000, 5 * gap)), p=direction(gap),
                            t=1000 - 500 * overlap[slot], x=scale(sum(seen), n * 2),
                            h=scale(sum(d > 0 for d in seen), n), d=scale(sum(d < 0 for d in seen), n),
                            q=len(seen) * 250, a=200 * turn, r=1000 * (slot == 2), c=1000 * has,
                            o=500 * (now[rival] - now[0]) if has else 0,
                            k=max(-1000, min(1000, 5 * (fit[rival] - fit[0]))) if has else 0)
    return (now, fit, overlap, past), active, values(2, k + 1)


def verdict(rule, active, memory, veto):
    scores = [0, None, None]
    args = {}
    for option, row in active.items():
        x = dict(row, m=memory[option - 1], n=memory[2 - option])
        args[option] = x
        scores[option] = polynomial(rule["install" if option == 1 else "restore"], x)
    return first_max(scores, veto), tuple(scores), args


def advance(rule, record, memory, decision, later):
    new = list(memory)
    present = later[decision]
    for option, view in record.items():
        diff = later[option] - later[0]
        selected = decision == option
        penalty = -1000 if selected and diff < 0 else 1000 if later[option] > present else 0
        fields = dict(view, y=500 * diff, l=direction(diff), e=penalty, w=selected * 1000,
                      j=500 * (diff if selected else later[option] - present))
        new[option - 1] = scale(polynomial(rule["update"], fields), 100000000)
    return tuple(new)


def close(act, later):
    val = later[act]
    best = max(x for x in later if x is not None)
    return act, val, int(val < later[0]), int(act == 0 and val < best), int(act == 2 and val < later[0])


def competition(log, seats, judge, aggregate):
    ranks = [0, None, None]
    base = log[seats[0]]
    t = len(base)
    for j in (1, 2):
        if seats[j] is None:
            continue
        contest = list(zip(log[seats[j]], base, strict=True))
        diffs = [b[1] - a[1] for b, a in contest]
        if aggregate:
            ranks[j] = sum(diffs)
        else:
            view = dict(t=500 * diffs[-1], x=scale(sum(diffs), 2 * t),
                        h=scale(sum(m > 0 for m in diffs), t), d=scale(sum(m < 0 for m in diffs), t),
                        z=scale(sum(b[0] != a[0] for b, a in contest), t), i=t * 200,
                        c=1000 * int(seats[3 - j] is not None), r=1000 * (j == 2))
            for letter, k in zip("uvw", (2, 3, 4), strict=True):
                view[letter] = scale(sum(a[k] - b[k] for b, a in contest), t)
            ranks[j] = polynomial(judge["probe"], view)
    return tuple(ranks)


def possible(stack, offer):
    return stack[-1], offer, stack[-2] if len(stack) > 1 else None


def move(stack, action, options):
    check(options[action] is not None)
    if action == 2:
        stack.pop()
    if action == 1:
        stack.append(options[1])
    check(stack[-1] == options[action])


def replay(menu, sheets, mode, intervention=None):
    """An eager observer on every earlier menu, even before the reviewer's offer."""
    held = mode in ("fixed", "masked")
    feedback = mode != "masked"
    eligible = mode in ("native", "probe", "cumulative", "no_rank_return", "no_review_return")
    shadow = ({-1: intervention} if held else {j: v for j, v in enumerate(menu) if v is not None})
    if not eligible and not held and mode != "coupled":
        shadow = {0: menu[0]}
    memories = dict.fromkeys(shadow, (0, 0))
    history = {key: [] for key in shadow}
    traces, choices, reviews = [], [], []
    rank, authority = [0], [0]
    previous_seats = None
    for turn, draft in enumerate(menu[1:], 1):
        challenger = None if draft is None else turn
        ranks = possible(rank, challenger)
        seats = possible(authority, challenger)
        acting = -1 if held else seats[0]
        status, facts, later = views(turn, ranks, sheets, not feedback)
        votes = {k: verdict(rule, facts, memories[k], mode == "no_rank_return")
                 for k, rule in shadow.items()}
        old = memories[acting]
        choice, scores, _ = votes[acting]
        if mode == "native" and previous_seats is not None:
            reviews.append(tuple(None if j is None else votes[j][0] for j in previous_seats))
        if mode == "static":
            choice = 0
        elif mode == "latest":
            choice = int(challenger is not None)
        elif mode == "greedy":
            choice = first_max(status[0])
        move(rank, choice, ranks)
        if feedback:
            for k, (vote, _, view) in votes.items():
                memories[k] = advance(shadow[k], view, memories[k], vote, later)
                history[k].append(close(vote, later))
        change = 0
        if mode == "coupled":
            change = choice
        if eligible:
            who = intervention if mode == "probe" else menu[acting]
            values = competition(history, seats, who, mode == "cumulative")
            change = first_max(values, mode == "no_review_return")
            if mode == "native":
                ballots = tuple(None if j is None else votes[j][0] for j in seats)
                traces.append((turn, ranks, seats, *status, old, choice, later, ballots, change, scores, values))
        move(authority, change, seats)
        choices.append((choice, change, rank[-1], authority[-1]))
        previous_seats = seats
    return tuple(choices), traces, reviews


BASE = dict(rank="35b 25d 20g 10i 10k", probe="1t 1u 1x 1v",
            install="100g 10f 8m -1", restore="100g 10f 8m -2", update="60m 40y", select="100ee 100jj")
BASELINES = ("static", "latest", "greedy", "frozen", "coupled", "cumulative",
             "no_review_return", "no_rank_return")
METHODS = {"S": "probe", "F": "fixed", "Z": "masked"}


def read_only(menus, bias, support, truth, target, fits):
    """Every nonempty program comes from the ordered, sealed list. No held labels."""
    check(len(menus) == 3 and all(len(m) == 6 for m in menus))
    check(all(m[1] == menus[0][1] for m in menus))
    effective, raw = [], []
    for menu in menus:
        past = [BASE]
        for draft in menu[1:]:
            past.append(draft if draft is not None else past[-1])
        effective.append(past)
        raw.append([BASE, *menu[1:]])
    paths, records, masks = [], [], []
    for k, menu in enumerate(raw):
        sheets = [None if r is None else checklist(r["rank"], support, truth, bias[r["rank"]]) for r in menu]
        masks.append([None if r is None else top(ordered(r["rank"], target), 16) for r in menu])
        choices, native, shadow = replay(menu, sheets, "native")
        paths.append(("native", k, choices))
        records.append(dict(sheets=sheets, native=native, reviews=shadow))
        for mode in BASELINES:
            paths.append((mode, k, replay(menu, sheets, mode)[0]))
        cache = {}
        for who, sequence in enumerate(effective):
            for generation, override in enumerate(sequence):
                for tag, mode in METHODS.items():
                    index = (mode, tuple(override[f] for f in
                                        (("probe",) if mode == "probe" else ("install", "restore", "update"))))
                    if index not in cache:
                        cache[index] = replay(menu, sheets, mode, override)[0]
                    paths.append((tag, who, generation, k, cache[index]))
    result = dict(choices=sorted(paths), observations=records, masks=masks, fixed=supervised(target, *fits))
    return result
