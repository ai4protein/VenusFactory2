"""Independent, synthetic tests of the two-stage offline decision updater."""
from dataclasses import FrozenInstanceError, replace
from itertools import product
import json
import unittest
from unittest.mock import patch

import numpy as np

from agent.scientist.evidence_lab import action_credit as ac, revision_rule as rr


def offer(key, a=(1, 1), b=(1, 1)):
    return rr.Offer(key, "src-" + key, "proposal-" + key,
                    tuple(f"{key}-{i}" for i in range(6)), a, b)


def formula(**changes):
    return json.dumps({**json.loads(ac.IDENTITY), **changes})


def expected(parent, case):
    # Clear denominators before comparing. This is independent of the float
    # margins and of the vectorized historical and prospective votes.
    x, y = case.a
    u, v = case.b
    enter, stay = {
        "original": (x + y, x + y + u + v),
        "cautious": (2*(x + y) - abs(x - y), 2*(u + v) - abs(u - v)),
        "permissive": (2*(x + y) + abs(x - y), u + v),
    }[parent]
    return "R" if enter <= 0 else ("A" if stay > 0 else "W")


class ActionCredit(unittest.TestCase):
    def test_three_parents_and_exact_ties(self):
        cases = [offer(str(i), (x, y), (u, v))
                 for i, (x, y, u, v) in enumerate(product((-3, -1, 0, 1, 3), repeat=4))]
        self.assertEqual(set(ac.PARENTS), {"original", "cautious", "permissive"})
        for parent in ac.PARENTS:
            actions = tuple(expected(parent, case) for case in cases)
            for program in (ac.IDENTITY, ac.SIGNED):
                self.assertEqual(ac.votes(ac.Update(parent, program, None), cases), actions)
            for start in range(0, len(cases), 400):
                subset = cases[start:start+400]
                history = ac.history(parent, subset, {case.key: (1, -1) for case in subset})
                self.assertEqual(tuple(row.action for row in history), actions[start:start+400])
            cancellation = formula(trial_delta=["neg", "parent"])
            self.assertEqual(set(ac.votes(ac.Update(parent, cancellation, None), cases)), {"R"})

    def test_refusals_use_each_parents_counterfactual_continuation(self):
        old = offer("old", (-3, -3), (1, 1))
        new = offer("new", (0, 0), (4, 4))
        gain = formula(trial_delta="entry_value")
        # All three parents refuse. Only the original would withdraw on a
        # forced trial, so only its entry value is positive with C = -3.
        for parent in ac.PARENTS:
            batch = ac.history(parent, [old], {"old": (-3, -3)})
            self.assertEqual(batch[0].action, "R")
            self.assertEqual(ac.votes(ac.Update(parent, gain, batch), [new]),
                             ("A",) if parent == "original" else ("R",))
            self.assertEqual(ac.votes(ac.Update(parent, gain, None), [new]), ("R",))

    def test_four_costs_can_change_distinct_decisions(self):
        deltas = dict(trial_delta=["sub", "missed", "harmful"],
                      keep_delta=["sub", "premature", "kept_loss"])
        # Each old example has just one nonzero cost. The first two terminal
        # signs alone would favor ignoring a missed entry or keeping a bad trial.
        for a, b, c, current, before, after in (
            (-1, 4, -3, (-1, 4), "R", "A"),
            (6, -5, 1, (1, 1), "A", "R"),
            (1, -2, 5, (1, -2), "W", "A"),
            (1, 1, -5, (1, 1), "A", "W"),
        ):
            past = offer("old", (a, a), (b, b))
            x, y = current
            new = offer("new", (x, x), (y, y))
            batch = ac.history("original", [past], {"old": (c, c)})
            for weight, prediction in ((0, before), (-1, before), (1, after), (2, after)):
                code = formula(**deltas, trial_weight=weight, keep_weight=weight)
                self.assertEqual(ac.votes(ac.Update("original", code, batch), [new]), (prediction,))

    def test_updated_parent_is_stable_across_batches_and_permutations(self):
        old = [offer("p", (3, 1), (-3, 4)), offer("q", (-2, 1), (2, 1))]
        cases = [offer(str(i), (i % 3, i % 5 - 2), (i % 9 - 4, i % 7 - 3))
                 for i in range(260)]
        for parent in ac.PARENTS:
            batch = ac.history(parent, old, {"p": (-8, -3), "q": (6, 7)})
            revised = ac.Update(parent, ac.SIGNED, batch)
            baseline = ac.votes(revised, cases)
            with patch.object(rr, "BATCH", 13):
                self.assertEqual(ac.votes(revised, cases[::-1]), baseline[::-1])
                self.assertEqual(ac.votes(replace(revised, records=batch[::-1]), cases), baseline)

    def test_current_b_is_never_read_before_admission(self):
        refused = offer("no", (-2, -2), (700, 800))
        admitted = offer("yes", (1, 1), (-3, -4))
        update = ac.Update("original", ac.IDENTITY, None)
        with patch.object(rr, "_decision", wraps=rr._decision) as decision, \
                patch.object(rr, "_pair_data", wraps=rr._pair_data) as pairs:
            self.assertEqual(ac.votes(update, [refused, admitted]), ("R", "W"))
            self.assertEqual([call.args[0] for call in decision.call_args_list], ["trial", "keep"])
            self.assertEqual(set(decision.call_args_list[0].args[2]), {"a", "s", "parent"})
            self.assertEqual(decision.call_args_list[1].args[2]["b"].shape, (1,))
            self.assertFalse(any(refused.b in call.args[0] for call in pairs.call_args_list))
        with patch.object(rr, "_decision", wraps=rr._decision) as decision:
            self.assertEqual(ac.votes(update, [refused]), ("R",))
            self.assertEqual([call.args[0] for call in decision.call_args_list], ["trial"])

    def test_only_permitted_expressions_and_information(self):
        for key, bad in (("trial_delta", "b"), ("trial_delta", "t"),
                         ("trial_weight", "same_b"), ("trial_weight", "b0"),
                         ("keep_weight", "continuation"), ("keep_delta", "c"),
                         ("keep_delta", ["import", "a"]), ("trial_delta", True),
                         ("trial_weight", float("nan")), ("keep_delta", 1001)):
            with self.assertRaises(ValueError):
                ac.Update("original", formula(**{key: bad}), None)
        for bad in ("{}", "0"*8001, ac.IDENTITY.replace("{", '{"trial_delta":2,'),
                    formula(unknown=1), formula(keep_delta=["add", 1])):
            with self.assertRaises(ValueError):
                ac.parse(bad)

    def test_missing_is_distinct_from_zero_and_constant_change(self):
        cases = [offer("new", (0, 0))]
        batch = ac.history("original", [offer("old")], {"old": (0, 0)})
        for delta, without, with_zero in (("observed", "R", "A"), ("continuation", "R", "R"),
                                           (1, "A", "A")):
            code = formula(trial_delta=delta)
            for data, prediction in ((None, without), (batch, with_zero)):
                self.assertEqual(ac.votes(ac.Update("original", code, data), cases), (prediction,))
        for bad in ((), [], list(batch), batch * (rr.MAX_HISTORY + 1)):
            with self.assertRaises(ValueError):
                ac.Update("original", ac.IDENTITY, bad)

    def test_refuse_relabelled_history_and_incomplete_outcomes(self):
        case = offer("old", (-3, 2), (5, 5))
        batch = ac.history("original", [case], {"old": (5, -5)})
        self.assertEqual(batch[0].action, "R")
        with self.assertRaises(ValueError):
            ac.Update("permissive", ac.IDENTITY, batch)
        with self.assertRaises(ValueError):
            ac.Update("original", ac.IDENTITY, (replace(batch[0], action="W"),))
        for invalid in ("unknown", np.array(["original"])):
            with self.assertRaises(ValueError):
                ac.Update(invalid, ac.IDENTITY, None)
        for missing in ({}, {"extra": (5, -5)}, {"old": (5, -5), "extra": (0, 0)},
                        {"old": (True, 1)}, {"old": (1,)}, {"old": [5, -5]}):
            with self.assertRaises(ValueError):
                ac.history("original", [case], missing)

    def test_identity_and_lineage_isolation(self):
        old, new = offer("old"), offer("new")
        batch = ac.history("original", [old], {"old": (0, 1)})
        update = ac.Update("original", ac.SIGNED, batch)
        with self.assertRaises(FrozenInstanceError):
            update.records = None
        for field in ("key", "proposal", "source"):
            with self.assertRaises(ValueError):
                ac.votes(update, [replace(new, **{field: getattr(old, field)})])
        with self.assertRaises(ValueError):
            ac.votes(update, [replace(new, journals=old.journals[:1] + new.journals[1:])])
        with self.assertRaises(ValueError):
            ac.Update("original", ac.SIGNED, batch + batch)
        for cases in ([], [new, new], [new, replace(new, key="alias")]):
            with self.assertRaises(ValueError):
                ac.votes(update, cases)

    def test_costs_match_all_signed_payoffs(self):
        rows = list(product((("R", False), ("R", True), ("W", False), ("A", True)),
                            range(-4, 5), range(-4, 5)))
        actions = np.array([a for (a, _), _, _ in rows])
        b = np.array([x for _, x, _ in rows], dtype=np.int64)
        c = np.array([y for _, _, y in rows], dtype=np.int64)
        keep = np.array([k for (_, k), _, _ in rows])
        table = ac.costs(actions, b, c, keep)
        self.assertEqual(set(table), ac.TERMS)
        for i, ((vote, advance), x, y) in enumerate(rows):
            pay = {"R": 0, "W": x, "A": x + y}
            regret = max(pay.values()) - pay[vote]
            amounts = {k: table[k][i] for k in ("missed", "harmful", "premature", "kept_loss")}
            self.assertEqual(sum(amounts.values()), regret)
            self.assertEqual(amounts["missed"], regret if vote == "R" else 0)
            entry_loss = max(0, min(-x, -x-y)) if vote != "R" else 0
            self.assertEqual(amounts["harmful"], entry_loss)
            self.assertEqual(amounts["premature"], max(0, y) if vote == "W" else 0)
            self.assertEqual(amounts["kept_loss"], max(0, -y) if vote == "A" else 0)
            self.assertEqual(table["entry_value"][i], x + y * advance)
            self.assertEqual(table["continuation"][i], y)
            self.assertEqual(table["miss_terminal"][i], max(0, y) if vote != "A" else 0)
            self.assertEqual(table["bad_terminal"][i], amounts["kept_loss"])
            for field, flag in (("refused", vote == "R"), ("withdrawn", vote == "W"),
                                ("accepted", vote == "A"), ("admitted", vote != "R"),
                                ("advance", advance)):
                self.assertEqual(table[field][i], int(flag))

    def test_costs_reject_ambiguous_or_unsafe_inputs(self):
        n = 20 * 10**9
        args = [np.array(["R", "W", "A"]), np.array([-n, 0, n], dtype=np.int64),
                np.array([n, 0, n], dtype=np.int64), np.array([False, False, True])]
        self.assertEqual(ac.costs(*args)["entry_value"].tolist(), [-n, 0, 2*n])
        self.assertEqual(ac.costs(*(x[:0] for x in args))["entry_value"].shape, (0,))
        for i, arg in enumerate(args):
            for bad in (arg[:1], arg[:, None], arg.tolist()):
                with self.assertRaises(ValueError):
                    ac.costs(*args[:i], bad, *args[i+1:])
        for i, bad in ((0, np.array(["R", "X", "A"])), (1, args[1].astype(float)),
                       (2, args[2].astype(np.uint64)), (2, args[2]+1), (1, args[1]-1),
                       (3, args[3].astype(int)), (3, ~args[3])):
            with self.assertRaises(ValueError):
                ac.costs(*args[:i], bad, *args[i+1:])
