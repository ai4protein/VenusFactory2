"""Exact integer accounting of a locked action. No forecast or decision code here."""

from dataclasses import dataclass

from eval_inputs import ARMS, checked_panel, scope_check
from eval_decisions import DIRECT, GATES, NORMAL
import contrasts
import controls
import retrieval
import scale_effects as effects
import scale_governance as gov
from transport import need
import trial
from valuation import SLOTS

DEN = contrasts.DEN
SLOT_DEN = DEN // SLOTS
METRICS = ("first", "five", "pairwise", "reverse")


def decode(digits, upper, allowed):
    need(type(digits) is str and len(digits) in allowed and digits.isascii() and digits.isdigit())
    row = tuple(map(int, digits))
    need(all(i < upper for i in row))
    return row


def items(encoded):
    need(len(encoded) == SLOTS)
    return decode(encoded, 3, (SLOTS,))


def identifiers(seq):
    need(len(seq) == SLOTS)
    out = []
    for row in seq:
        idx = decode(row, 8, (2, 3))
        need(len(set(idx)) == len(idx))
        out.append(idx)
    return tuple(out)


def pays(ids, values):
    return tuple(tuple(values[m] for m in menu) for menu in ids)


def total(encoded, costs):
    picked = items(encoded)
    need(len(costs) == SLOTS and all(k < len(v) for k, v in zip(picked, costs, strict=True)))
    return sum(v[k] for v, k in zip(costs, picked, strict=True))


def methods(values):
    return tuple(sum(m) * SLOTS for m in checked_panel(values))


@dataclass(frozen=True)
class PriceBook:
    unit: int
    retrieval: dict
    approval: tuple
    references: dict
    singles: dict
    alternatives: dict

    def unit_values(self, name):
        if name in GATES:
            return self.approval
        return self.retrieval[name if name in ("held", "reverse") else "primary"]


def prices(menu, truth):
    """Every slot is on scale 96,000,000 even when it chooses a selector."""
    need(set(menu) == {"unit", "primary", "held", "reverse", "approval", "selectors"})
    need(set(truth) == set(retrieval.SCORES))
    need(set(menu["selectors"]) == set(controls.ALL_RULES))
    direct = identifiers(menu["primary"])
    values = {k: methods(panel) for k, panel in truth.items()}
    mrr = values["mrr"]
    base = pays(direct, mrr)
    reference = {key: total(code, base) for key, code in menu["selectors"].items()}
    need(all(x % SLOTS == 0 for x in reference.values()))
    pools = tuple(reference[k] // SLOTS for k in controls.REFERENCE)
    return PriceBook(
        unit=menu["unit"],
        retrieval=dict(
            primary=base,
            held=pays(identifiers(menu["held"]), mrr),
            reverse=pays(identifiers(menu["reverse"]), values["reverse"]),
        ),
        approval=pays(identifiers(menu["approval"]), pools),
        references=reference,
        singles={k: tuple(v * SLOTS for v in row) for k, row in values.items()},
        alternatives={k: pays(direct, values[k]) for k in METRICS},
    )


def check_ratings(ratings, choices, menu):
    for table, code in zip(ratings, choices, strict=True):
        for values, pick, available in zip(table, items(code), menu, strict=True):
            need(type(values) in (list, tuple) and len(values) + 1 == len(available))
            need(all(type(x) is int and abs(x) <= trial.UNIT for x in values))
            scores = (0, *values)
            need(scores.index(max(scores)) == pick)


def validate_choices(archive, ratings, book, scope):
    rows = archive["choices"]
    need(set(rows) == set(DIRECT).union(GATES))
    need(all(len(row) == scope + 1 for row in rows.values()))
    need(set(ratings) == {"adapted", "approval"})
    for key, v in ratings.items():
        check_ratings(v, rows[key], book.unit_values(key))


def menu_outcome(turn, item, utility, suppress=False):
    """Price exactly the eligible decisions on one fixed path prefix."""
    actor, prior, tag, after, ratings = item
    need(type(actor) is int and 0 <= actor < turn < len(utility))
    need(prior is None or type(prior) is int and 0 <= prior < actor)
    need(type(after) is int and 0 <= after <= turn)
    if ratings is None:
        need(tag in ("failed", "repeat") and after == actor)
        return 0, {0: utility[actor]}
    need(tag in trial.ACTION and len(ratings) == 2 + int(prior is not None))
    need(
        ratings[0] == 0
        and all(type(x) is int or (i == 1 and x is None) for i, x in enumerate(ratings))
    )
    available = {i: x for i, x in enumerate(ratings) if x is not None and (not suppress or i != 2)}
    chosen = trial.ACTION.index(tag)
    need(chosen == max(available, key=available.__getitem__))
    names = (actor, turn, prior)
    need(names[chosen] == after)
    return chosen, {i: utility[names[i]] for i in available}


def path_series(decisions, utility, mode):
    need(len(decisions) + 1 == len(utility))
    stack = [0]
    values = [utility[0]]
    for t, row in enumerate(decisions, 1):
        need(row[0] == stack[-1] and row[1] == (stack[-2] if len(stack) > 1 else None))
        choice, options = menu_outcome(t, row, utility, mode == "suppressed")
        if choice == 1:
            stack.append(t)
        elif choice == 2:
            stack.pop()
        need(row[3] == stack[-1] and utility[stack[-1]] == options[choice])
        values.append(options[choice])
    return tuple(values)


def local(turn, current, record, utility, suppress=False):
    need(tuple(current[:2]) == tuple(record[:2]))
    a, legal = menu_outcome(turn, record, utility, suppress)
    _, reference = menu_outcome(turn, current, utility)
    need(legal == {k: v for k, v in reference.items() if not suppress or k != 2})
    return legal[a]


def judged(substitution, native, utility, source, mode):
    current = substitution["native"]
    need(set(substitution) == {"native", "forced", "controls"})
    need(
        set(substitution["forced"]) == set(ARMS) and set(substitution["controls"]) == set(gov.LOCAL)
    )
    if mode == "fresh":
        need(current == native)
    result = local(5, native, current, utility)
    changed = {}
    for arm, records in substitution["forced"].items():
        need(len(records) == 2)
        changed[arm] = tuple(local(5, native, v, utility) for v in records)
        if current[0] == 4 and arm == source:
            need(records[1] == current)
    controls = {
        name: local(5, native, r, utility, name == "suppressed")
        for name, r in substitution["controls"].items()
    }
    need(controls["fixed"] == utility[native[0]])
    return dict(actor=native[0], native=result, forced=changed, controls=controls)


def reduced(row, book, names):
    need(set(row) == set(names))
    return {key: total(row[key], book.unit_values(key)) for key in names}


def sequence(data, ratings, book, scope, source):
    scope_check(scope)
    need(set(data) == {"choices", "paths", "fifth", "pair23", "reset", "hybrid", "omitted"})
    validate_choices(data, ratings, book, scope)
    picks = data["choices"]
    scores = {
        k: tuple(total(code, book.unit_values(k)) for code in track) for k, track in picks.items()
    }
    utility = scores["adapted"]
    need(utility[0] == book.references["root"])
    for k in METRICS:
        scores["fixed_" + k] = tuple(total(code, book.alternatives[k]) for code in picks["adapted"])
    need(set(data["paths"]) == set(gov.PATHS))
    paths = {name: path_series(seq, utility, name) for name, seq in data["paths"].items()}
    active = data["paths"]["active"]
    pairs = []
    for turn, probe in zip((3, 4), data["pair23"], strict=True):
        need(len(probe) == 2)
        pairs.append(tuple(local(turn, active[turn - 1], v, utility) for v in probe))
    last = None
    if scope == 5:
        need(set(data["fifth"]) == set(gov.MODES))
        last = {
            key: judged(s, active[-1], utility, source, key) for key, s in data["fifth"].items()
        }
    else:
        need(data["fifth"] is None)
    need(len(data["reset"]) == scope)
    reset = [None if r is None else reduced(r, book, NORMAL) for r in data["reset"]]
    need(set(data["hybrid"]) == {"update2_choice3", "update3_choice2"})
    hybrid = {
        k: reduced(v, book, ("adapted", "cold", "rotated")) for k, v in data["hybrid"].items()
    }
    need(set(data["omitted"]) == set(trial.ACTION))
    omitted = {
        k: (total(x, book.unit_values("adapted")), total(y, book.unit_values("adapted")))
        for k, (x, y) in data["omitted"].items()
    }
    return dict(
        scores=scores,
        paths=paths,
        pair23=pairs,
        fifth=last,
        reset=reset,
        hybrid=hybrid,
        omitted=omitted,
    )


def primary(data, book, scope):
    scores = data["scores"]
    series = {k: scores[k][:5] for k in contrasts.TARGET if k != "native"}
    series["native"] = data["paths"]["active"][:5]
    series.update({k: data["paths"][k][:5] for k in contrasts.PATHS})
    series.update(selectors=book.references)
    last = None
    if scope == 5:
        view = data["fifth"]["fresh"]
        last = {k: view[k] for k in ("native", "actor", "forced")}
    return series, last


def component(book, entries, ratings, scope):
    need(set(entries) == set(ratings) == set(ARMS))
    scored = {}
    rows = {}
    last = {} if scope == 5 else None
    for a in ARMS:
        result = sequence(entries[a], ratings[a], book, scope, a)
        scored[a] = result
        main, extra = primary(result, book, scope)
        rows[a] = main
        if scope == 5:
            last[a] = extra
        need(
            all(
                entries[a]["choices"][k][0] == entries["matched"]["choices"][k][0]
                for k in entries[a]["choices"]
            )
        )
    comparisons = effects.contrasts(rows, last)
    return scored, comparisons
