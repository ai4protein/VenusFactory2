"""Synthetic, standard-library-only tests for offline bibliographic decisions."""

from dataclasses import FrozenInstanceError, replace
from fractions import Fraction as Q
from itertools import product
import json
import unittest

from agent.scientist.evidence_lab.offline_replay import Rule, START, State


def vector(*values):
    return tuple(map(Q, values))


def signal(x=1, y=1):
    return (vector(x, y),)


def rule(entry="u", keep="u"):
    return dict(entry=entry, keep=keep)


class RuleTest(unittest.TestCase):
    def test_snapshot_and_serialization(self):
        raw = rule(["mul", "d", 0.123456], ["ifpos", "over", -8, "last"])
        frozen = Rule(raw)
        self.assertEqual(Rule.parse(json.dumps(raw)), frozen)
        raw["entry"].clear()
        copy = frozen.to_data()
        copy["keep"][1] = "rate"
        self.assertEqual(frozen.to_data(), rule(["mul", "d", 0.123456],
                                                ["ifpos", "over", -8, "last"]))
        self.assertEqual(Rule.parse('{"entry":-8.00000000,"keep":1e-6}').to_data(),
                         rule(-8, 0.000001))
        self.assertEqual(START.to_data(), {name: ["add", "u", ["mul", "n", "avg"]]
                                          for name in ("entry", "keep")})

    def test_invalid_json_numbers_and_keys(self):
        for token in ("8.000000000000000000000000000000001", "0.123456000000000001",
                      "1e-99999999", "-1e99999999", "NaN", "-Infinity", "true", "null"):
            with self.subTest(token=token), self.assertRaises(ValueError):
                Rule.parse('{"entry":' + token + ',"keep":1}')
        for text in ('{"entry":0,"k\\u0065ep":0,"keep":0}', "[]", "", " " * 8001,
                     "[" * 1800 + "]" * 1800, b"{}"):
            with self.assertRaises(ValueError):
                Rule.parse(text)

    def test_validate_entire_program(self):
        for bad in (None, {}, {"entry": 0}, {**rule(), "extra": 1}, [0, 1],
                    rule(["ifpos", 1, 1, ["unknown", 0]]), rule(0, ["abs", 1, 2]),
                    rule("b"), rule("c"), rule(1, ("abs", "u")), rule(False),
                    rule(float("inf")), rule(float("nan")), rule(1e-7), rule(-9), rule(Q(1))):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                State(bad)

    def test_size_limits_per_tree_and_cycles(self):
        def tree(n):
            if n == 1:
                return "u"
            return ["mul", tree(n // 2), tree(n - n // 2)]

        full = ["abs", tree(24)]  # 24 leaves, 23 products, 1 abs
        r = State(rule(full, full))
        self.assertEqual(r.begin(signal()).trial(vector(0)).actions, ("A",))
        deep = 0
        for _ in range(7):
            deep = ["abs", deep]
        Rule(rule(deep, deep))
        cycle = ["abs"]
        cycle.append(cycle)
        for invalid in (["abs", full], ["abs", deep], cycle):
            with self.assertRaises(ValueError):
                Rule(rule(1, invalid))

    def test_full_scores_exact_ties_and_clipping(self):
        tests = (
            (["sub", ["mul", 8, 8], ["mul", 8, 4]], False),
            (["add", ["mul", -8, 8], ["mul", 8, 4]], False),
            (["div", 1, ["div", 0.000001, 2]], False),
            (["div", -1, -0.000001], True),
            (["div", 1, 0], False),
            (["sub", ["add", 0.1, 0.2], 0.3], False),
            (["ifpos", 0, -1, ["max", ["min", 1, 2], -1]], True),
            (["abs", -0.000001], True),
        )
        for expr, positive in tests:
            with self.subTest(expr=expr):
                entry = State(rule(expr, expr)).begin(signal(-1, -1))
                self.assertEqual(entry.admit, (positive,))
                self.assertEqual(entry.trial(vector(-1)).forced, (positive,))


class ReplayTest(unittest.TestCase):
    def test_four_simultaneous_decisions(self):
        origin = State()
        entry = origin.begin(signal() * 4)
        trial = entry.trial(vector(0, 0, 0, 0))
        self.assertEqual(entry.admit, (True,) * 4)
        self.assertEqual(trial.actions, ("A",) * 4)
        bad = trial.finish(vector(-4, -4, -4, -4))
        good = trial.finish(vector(4, 4, 4, 4))
        self.assertEqual(origin.history, ())
        self.assertEqual(bad.begin(signal() * 4).admit, (False,) * 4)
        self.assertEqual(good.begin(signal() * 4).admit, (True,) * 4)
        self.assertEqual(bad.begin(signal() * 4).trial(vector(0, 1, -1, 2)).forced,
                         (False, True, False, True))
        self.assertEqual(tuple(h.gain for h in bad.history), vector(-2, -2, -2, -2))

    def test_refused_observations_feed_only_matching_histories(self):
        entry = State().begin(signal(-1, -1))
        trial = entry.trial(vector(3))
        self.assertEqual((entry.admit, trial.forced, trial.actions), ((False,), (True,), ("R",)))
        state = trial.finish(vector(5))
        row, = state.history
        self.assertEqual((row.target, row.gain), (4, 0))
        next_entry = state.begin(signal(-1, -1))
        self.assertEqual(next_entry.admit, (True,))
        self.assertEqual(next_entry.trial(vector(1)).forced, (True,))
        self.assertEqual(next_entry.trial(vector(0)).forced, (False,))
        self.assertEqual(state.begin(signal()).trial(vector(-2)).forced, (False,))
        self.assertEqual(state.begin(signal(1, -1)).admit, (True,))

    def test_zero_scale_and_ties(self):
        state = State()
        for _ in range(2):
            trial = state.begin(signal(0, 0)).trial(vector(0))
            self.assertEqual(trial.actions, ("R",))
            self.assertEqual(trial.forced, (False,))
            state = trial.finish(vector(0))
        self.assertEqual(State().begin(signal()).trial(vector(-2)).actions, ("W",))

    def test_exact_normalization_and_means_on_both_levels(self):
        # Scale (4 + 1 + 2 + 0 + 3) / 5 = 2. Chosen slots 1 and 3.
        expected = dict(u=2, d=0, n=4, avg=0.5, mag=0.75, under=0.625,
                        over=0.125, rate=0.5, last=1.5)
        initial = (signal() + signal(0, 1)) * 2
        b = vector(0, 0, 0, 0)
        for stage, (name, value) in product(("entry", "keep"), expected.items()):
            with self.subTest(stage=stage, name=name):
                check = ["abs", ["sub", name, value]]
                formula = ["ifpos", "n", check, ["sub", "u", "d"]]
                program = rule(1, 1)
                program[stage] = formula
                first = State(program).begin(initial).trial(b)
                if stage == "entry":
                    self.assertEqual(first.entry.admit, (True, False, True, False))
                    past = first.finish(vector(-2, 4, 0, 6))
                    self.assertEqual(past.begin(signal(4, 4) * 4).admit, (False,) * 4)
                else:
                    self.assertEqual(first.forced, (True, False, True, False))
                    past = first.finish(vector(-1, 2, 0, 3))
                    self.assertEqual(past.begin(signal(6, 6) * 4).trial(b).forced, (False,) * 4)

    def test_count_cap_and_scaled_clipping(self):
        score = ["add", ["abs", ["sub", "u", 8]],
                 ["abs", ["sub", "n", ["mul", 8, 4]]]]
        state = State(rule(score, 0))
        zeros = vector(0, 0, 0, 0)
        for _ in range(9):
            state = state.begin(signal() * 4).trial(zeros).finish(zeros)
        self.assertEqual(len(state.history), 36)
        self.assertEqual(state.begin(signal() * 4).admit, (False,) * 4)

    def test_successor_bound_before_trial_and_parent_decides(self):
        state = State(rule())
        candidate = rule(["sub", "n", 0], -1)
        entry = state.begin(signal(), proposal=candidate)
        candidate["entry"][1] = "u"
        trial = entry.trial(vector(0))
        self.assertEqual(trial.actions, ("A",))
        child = trial.finish(vector(-4))
        self.assertEqual(child.program, Rule(rule(["sub", "n", 0], -1)))
        self.assertEqual(child.history[0].gain, -2)
        self.assertEqual(child.begin(signal()).trial(vector(1)).actions, ("W",))
        self.assertEqual(State(child.program).begin(signal()).admit, (False,))
        self.assertIs(child.failed(), child)
        self.assertEqual(state.program, Rule(rule()))
        self.assertFalse(state.history)

    def test_refusal_and_withdrawal_keep_parent_and_record_outcomes(self):
        parent = State(rule())
        proposal = Rule(rule(1, 1))
        for signals, b, expected in ((signal(-1, -1), 3, "R"), (signal(), -3, "W")):
            trial = parent.begin(signals, proposal=proposal).trial(vector(b))
            result = trial.finish(vector(100))
            self.assertIs(result.program, parent.program)
            self.assertEqual(result.history[-1].action, expected)
            self.assertIs(result.failed(), result)
        self.assertIs(parent.begin(signal()).trial(vector(1)).finish(vector(1)).program,
                      parent.program)

    def test_timing_immutability_and_invalid_batches(self):
        state = State()
        entry = state.begin(signal(), proposal=START)
        trial = entry.trial(vector(-1))
        complete = trial.finish(vector(1))
        for obj, name, value in ((state, "history", ()), (entry, "admit", (False,)),
                                 (trial, "forced", (False,)), (entry, "proposal", None),
                                 (trial, "actions", ("R",)), (complete.history[0], "b", Q(2)),
                                 (entry.proposal, "entry", "avg")):
            with self.assertRaises(FrozenInstanceError):
                setattr(obj, name, value)
        with self.assertRaises((TypeError, ValueError)):
            replace(entry, admit=(False,))
        with self.assertRaises((TypeError, ValueError)):
            replace(trial, forced=(False,))
        with self.assertRaises(TypeError):
            state.begin(signal(), b=vector(1))
        with self.assertRaises(TypeError):
            entry.trial(vector(1), c=vector(1))
        with self.assertRaises(TypeError):
            trial.finish(vector(1), proposal=START)
        self.assertFalse(hasattr(entry, "finish"))
        self.assertFalse(hasattr(trial, "c"))
        for invalid in ((), signal() * 2, signal() * 5, list(signal()), ([Q(1), Q(2)],),
                        ((1, Q(2)),), (vector(1),), (vector(1, 2, 3),)):
            with self.assertRaises(ValueError):
                state.begin(invalid)
        for invalid in ((), vector(1, 2), [Q(1)], (1,), (True,), (1.0,),
                        (Q(1 << 4096),), (Q(1, 1 << 4096),)):
            with self.assertRaises(ValueError):
                entry.trial(invalid)
            with self.assertRaises(ValueError):
                trial.finish(invalid)
        with self.assertRaises(ValueError):
            complete.begin(signal() * 4)
        with self.assertRaises(ValueError):
            state.begin(signal() * 4, proposal=START)
        with self.assertRaises(ValueError):
            state.begin(signal(), proposal=rule(0, "bad"))
        panel = state.begin(signal() * 4).trial(vector(1, 2, 3, 4)).finish(vector(1, 2, 3, 4))
        with self.assertRaises(ValueError):
            panel.begin(signal())
        self.assertIs(state.failed(), state)
        self.assertFalse(state.history)
        self.assertEqual(trial.finish(vector(1)), complete)

    def test_hindsight_identity_and_nonadditive_actual_errors(self):
        for a, k, b, c in product((0, 1), (0, 1), range(-2, 3), range(-2, 3)):
            trial = State(rule(a, k)).begin(signal()).trial(vector(b))
            row, = trial.finish(vector(c)).history
            self.assertEqual(row.gain, Q(a * (b + k * c), 2))
            self.assertEqual(row.gain + sum(row.costs(True)), Q(max(0, b, b + c), 2))
            self.assertTrue(all(type(t) is Q and t >= 0 for t in row.costs()))
        row, = State(rule(1, 1)).begin(signal()).trial(vector(2)).finish(vector(-4)).history
        self.assertEqual(row.costs(), vector(0, 1, 0, 2))
        self.assertEqual(row.costs(True), vector(0, 0, 0, 2))


if __name__ == "__main__":
    unittest.main()
