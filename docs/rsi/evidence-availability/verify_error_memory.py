"""Readback by deleting polynomial terms, without importing the Scientist engine."""
from functools import lru_cache
from math import prod

import access_oracle as oracle
import access_recompute as numerical
from availability import need, pack


def event(action, option, selected, baseline):
    gain = baseline-selected
    if -1000 < gain < 1000:
        return None
    if option == 1 and action == 1:
        return "wrong_install" if gain < 0 else "good_install"
    if option == 2 and action == 2:
        return "wrong_return" if gain < 0 else "good_return"
    if action == 0 and option == 1:
        return "false_refusal" if gain > 0 else "avoided_install"
    if action == 0 and option == 2:
        return "missed_return" if gain > 0 else "avoided_return"
    return None


def altered(rule, signals, absent):
    acc = 0
    for coefficient, terms in oracle.read_terms("update", rule["update"]):
        if set(terms).isdisjoint(absent):
            acc += coefficient*prod(signals[letter] for letter in terms)*1000**(2-len(terms))
    return oracle.signed(acc, 100000)


def choice(rule, menu, credit):
    scores = [(0, 0)]
    for index, signals in menu.items():
        values = dict(signals, m=credit[index-1], n=credit[2-index])
        scores.append((-oracle.score(rule, ("keep", "install", "restore")[index], values), index))
    return min(scores)[1]


def evaluate(records, known, reviewers):
    done, rows = [], []
    for j, (line, signals) in enumerate(records):
        _, identity, current, actual, predictions = line
        rule = reviewers[identity]
        need(choice(rule, signals, current) == actual)
        if done:
            exposed, act, options, observed = done[-1]
            state = oracle.remember(rule, done[:-1])
            fields, costs = oracle.credit(exposed, act, state, options, observed)
            for option in (1, 2):
                if option not in fields:
                    need(current[option-1] == state[option-1])
                    continue
                raw = fields[option]
                kind = event(act, option, costs[option], costs[0])
                if kind is None:
                    continue
                values = []
                for omit in (set(), {"e"}, {"e", "y", "j", "l"}):
                    score = altered(rule, raw, omit)
                    next_state = [score, current[1]] if option == 1 else [current[0], score]
                    values.append([score, choice(rule, signals, next_state)])
                need(values[0] == [current[option-1], actual])
                rows.append([j, act, option, kind, *values])
        if j < 3:
            done.append((signals, actual, predictions, [known[j+1]]))
    return rows


def alternative(reference, group, facts, versions):
    known = group["known"]
    _, cases, fixed = numerical.conventional(reference, group["x"], known)

    @lru_cache(maxsize=512)
    def progression(cold, adapt):
        return oracle.estimate(cases, known, dict(rank=cold, probe=adapt))[1]

    output = []
    for block, arm, rules in versions:
        last = None
        for g in (1, 2, 3, 4, 5):
            last = rules[g-1] or last
            offer = [rule if j < g else None for j, rule in enumerate(rules)]
            probabilities = [progression(p["rank"], p["probe"]) if p is not None else None for p in offer]
            x = oracle.journey(known, fixed, [last], rotation=facts["index"] % 4)
            y = oracle.journey(known, probabilities, offer)
            original = facts["results"][len(output)]
            need((original["block"], original["arm"], original["generation"]) == (block, arm, g))
            need(pack(numerical.expand(x, fixed, known)) == pack(original["common"]))
            need(pack(numerical.expand(y)) == pack(original["active"]))
            output.append([block, arm, g, evaluate(x, known, [last]), evaluate(y, known, offer)])
    need(len(output) == len(facts["results"]) == 180)
    return output
