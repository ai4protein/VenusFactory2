"""Recount the value of each recorded decision without vectorized menu lookups."""
from collections import Counter

import decision_tracks as t
import numpy as np
from rank_data import need


def grade(counts, observed, targets, action, absent):
    """Use sets of maximizers to classify ambiguous evidence without tie breaking."""
    choice = targets[action]
    delta = choice-targets[0]
    available = set(targets)
    correct = {i for i in available if targets[i] == max(targets.values())}
    audit = {i for i in available if observed[i] == min(observed[j] for j in available)}
    inferior = action not in correct
    many = len(available) > 1
    counts["decisions"] += 1
    counts["offers"] += 1 in available
    counts["predecessors"] += 2 in available
    counts["opportunities"] += many
    counts["immediate_flat"] += (many and audit == available)
    counts["terminal_varies"] += (available != correct)
    if 1 not in available:
        counts["invalid" if absent else "duplicate"] += 1
    counts[("keep", "install", "restore")[action]] += 1
    if correct == {1}:
        counts["offer_best_alone"] += 1
        counts["best_offer_missed"] += action != 1
    if correct == {2}:
        counts["previous_best_alone"] += 1
        counts["best_previous_missed"] += action != 2
    if action and delta < 0:
        counts[("install_harmed" if action == 1 else "restore_harmed")] += 1
        counts["harm_total"] -= delta
    if action and delta > 0:
        counts["install_helped" if action == 1 else "restore_helped"] += 1
        counts["gain_total"] += delta
    if inferior:
        counts["below"] += 1
        counts["loss_total"] += max(targets.values())-choice
        counts[("keep_missed", "install_suboptimal", "restore_suboptimal")[action]] += 1
        if audit == available:
            why = "flat_errors"
        elif not audit & correct:
            why = "disjoint_errors"
        elif action in audit:
            why = "tie_errors"
        else:
            why = "departures"
        counts[why] += 1


def recompute(offers, block, reference, held, data):
    n = held.n
    raw, stats, actions = {}, {}, {}
    fixed = [held.values(m).tolist() for m in reference.fixed]
    for h in t.book.ARMS:
        history = offers[block, h]
        active = [fixed[0]]
        for rule in history:
            active.append(active[-1] if rule is None else held.values(rule.rank).tolist())
        for g in range(6):
            raw[h, "draft", g] = [5*x for x in active[g]]
            for name, row in zip(t.d.FIXED[1:], fixed[1:], strict=True):
                raw[h, name, g] = [5*x for x in row]
            if g:
                stats[h, "native", g] = Counter()
                actions[h, g] = []
            stats[h, "judge", g] = Counter()
        for idx, (arm, setting, generation, label) in enumerate(t.KEYS):
            if arm != h:
                continue
            controlled = setting == "judge"
            mode = setting if label == "aligned" else setting+"_"+label
            matrix = fixed if controlled else active
            if controlled:
                raw[h, mode, generation] = []
                if label in ("first", "aligned"):
                    flat = "flat_first" if label == "first" else "flat"
                    raw[h, flat, generation] = []
            else:
                raw[h, mode, 0] = [5*x for x in fixed[0]]
                for k in range(1, 6):
                    raw[h, mode, k] = []
            for j, turns in enumerate(data[idx].tolist()):
                score = 0
                ties = 0
                for step, record in enumerate(turns, 1):
                    menu = {k: matrix[pos][j] for k, pos in enumerate(record[1:4]) if pos >= 0}
                    audit = record[5:8]
                    act = record[8]
                    if len(set(r for r in audit if r)) == 1:
                        ties += 1
                    score += menu[act]
                    if not controlled:
                        raw[h, mode, step].append(5*menu[act])
                    if label == "aligned":
                        g = generation if controlled else step
                        if not controlled:
                            actions[h, g].append(act)
                        grade(stats[h, setting, g], audit, menu, act,
                              not controlled and history[step-1] is None)
                if controlled:
                    raw[h, mode, generation].append(score)
                    if label in ("first", "aligned"):
                        raw[h, flat, generation].append(332640*ties)
    need(all(len(v) == n for v in raw.values()))
    return raw, stats, actions


def verify(offers, block, reference, held, data, actual):
    raw, stats, actions = recompute(offers, block, reference, held, data)
    scores, counts, acts = actual
    need(set(raw) == set(scores) and set(stats) == set(counts) and set(actions) == set(acts))
    for key, expected in raw.items():
        need(np.array_equal(scores[key], np.array(expected, dtype=np.int64)))
    need(counts == stats)
    need(all(acts[k].tolist() == v for k, v in actions.items()))
    return dict(trajectories=len(raw)*held.n, counts=len(stats), actions=len(actions)*held.n)
