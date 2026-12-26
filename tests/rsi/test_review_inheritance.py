"""Hand-scored synthetic trials for the fixed-admission review generator."""
from collections import Counter
from copy import deepcopy
import json
import unittest

from scripts.evidence_lab.run_review_inheritance import policy


# Both programs search five positions. For the small signals in these tests
# the first always withdraws a trial and the second always continues it.
STOP = dict(seed=[50, 100], direction=[0, 1], window=1, regions=[])
GO = dict(seed=[50, -100], direction=[0, 1], window=1, regions=[])


def answer(program):
    return json.dumps(dict(hypothesis="h", rationale="r", falsifier="f", program=json.dumps(program)))


def block(z, x=2, y=3):
    # The last two entries must have no effect, regardless of terminal gain.
    return Counter({(x, y, z): 2, (0, 50, 100): 4, (-1, 99, -100): 1})


def state(question):
    return json.loads(question.splitlines()[-1])


class ReviewGenerator(unittest.TestCase):
    def test_schema_has_no_gate_and_rejects_duplicate_or_unsafe_fields(self):
        self.assertEqual(policy.parse(answer(STOP)), STOP)
        regional = dict(STOP, direction=[0, 0], regions=[[1, 2, -5, 5, 0, 2]])
        self.assertEqual(policy.parse(answer(regional)), regional)
        for update in (dict(window=True), dict(window=0), dict(window=5), dict(gate=-1),
                       dict(seed=[-1, 0]), dict(seed=[101, 0]), dict(seed=[10, 10001]),
                       dict(direction=[-101, 2]), dict(direction=[0, 0]), dict(direction=[1]),
                       dict(seed=[1, False]), dict(regions=[[1, 0, 0, 1, 2, 3]]),
                       dict(regions=[[0, 1, 1, 0, 2, 3]]), dict(regions=[[0]*6]*5),
                       dict(regions=[[1]*5]), dict(regions=[[0, 1, 0, 1, 1, 10001]]),
                       dict(regions=None)):
            with self.subTest(update=update), self.assertRaises(ValueError):
                policy.parse(answer(dict(STOP, **update)))
        fields = json.loads(answer(STOP))
        for malformed in (dict(fields, hypothesis=" "), dict(fields, extra="f"),
                          dict(fields, program=STOP),
                          dict(fields, program='{"seed":[1,0],'+fields["program"][1:])):
            with self.assertRaises(ValueError):
                policy.parse(json.dumps(malformed))
        with self.assertRaises(ValueError):
            policy.parse('{"rationale":"duplicate",'+answer(STOP)[1:])

    def test_fixed_gate_additive_inclusive_regions_and_common_start(self):
        program = dict(seed=[75, 2], direction=[40, -1], window=1,
                       regions=[[1, 4, -2, 4, 1, 2], [4, 6, 4, 4, 1, -3]])
        initial = policy.rule(program, 0)
        # At the shared boundary, 4 equals 2+1+1. Outside one region it passes.
        self.assertFalse(policy.keep(initial, 4, 4))
        self.assertTrue(policy.keep(initial, 5, 4))
        for x in (-3, 0):
            self.assertFalse(policy.keep(policy.rule(GO, 0), x, 10000))
        self.assertEqual(policy.rule(program, 2)["carry"], 100)
        self.assertEqual(policy.rule(program, -2)["carry"], 0)
        self.assertEqual(policy.rule(program, 0, common=True),
                         dict(carry=50, cut=0, regions=[[1, 4, -2, 4, 0], [4, 6, 4, 4, 0]]))
        self.assertEqual(policy.rule(program, 1, common=True),
                         dict(carry=90, cut=-1, regions=[[1, 4, -2, 4, 2], [4, 6, 4, 4, -3]]))
        with self.assertRaises(ValueError):
            policy.rule(program, 3)

    def test_terminal_cost_multiplicities_and_exact_comparison(self):
        candidate = dict(carry=25, cut=0, regions=[])
        samples = Counter({(3, -1, 11): 2, (4, -1, -7): 3, (3, -1, -8): 1,
                           (4, -1, 1): 2, (1, 0, 0): 2, (0, -1, 10): 9, (-1, 1, 100): 9})
        self.assertEqual(policy.cost(candidate, samples), 2*11+3*7)
        self.assertFalse(policy.keep(candidate, 3, -1))
        self.assertTrue(policy.keep(candidate, 4, -1))

    def test_window_tie_order_and_five_positions(self):
        p = dict(seed=[0, 0], direction=[0, 10], window=1, regions=[])
        prior = [block(11, y=5)]*3 + [block(-5, y=5)]*3
        self.assertEqual(policy.fit(p, []), dict(step=0, scores=None, rule=policy.rule(p, 0)))
        recent = policy.fit(p, prior)
        self.assertEqual(recent["scores"], [30, 30, 0, 30, 0])
        self.assertEqual(recent["step"], 1)
        full = policy.fit(dict(p, window=2), prior)
        self.assertEqual(full["scores"], [30, 30, 66, 30, 66])
        self.assertEqual(full["step"], 0)
        self.assertEqual(policy.fit(p, [block(7, y=-3)]*3)["step"], -1)
        self.assertEqual(policy.fit(p, [block(0)]*3)["step"], 0)
        self.assertEqual(policy.fit(STOP, [block(10)]*3)["scores"], [60]*5)
        self.assertEqual(policy.fit(STOP, [], common=True)["rule"], policy.rule(policy.INITIAL, 0))


class ReviewHistory(unittest.TestCase):
    def setUp(self):
        self.past = [block(8)]*3
        self.first = policy.advance([], "inherit", STOP, None, [], self.past)
        self.path = [self.first]

    def test_initialize_even_on_losses_and_preserve_failure(self):
        self.assertEqual(self.first["gains"], [-16, -16, -16])
        self.assertEqual(self.first["action"], "initialize")
        self.assertEqual(self.first["retained"], STOP)
        self.assertEqual(self.first["cells"][2], [6, 12, 18, 48, 2, 0, 32])
        failed = policy.advance([], "inherit", None, "timeout", [], self.past)
        self.assertEqual(failed["action"], "failed")
        self.assertEqual(failed["retained"], policy.INITIAL)
        self.assertIsNone(failed["proposal"])
        self.assertEqual(failed["gains"], [0, 0, 0])
        self.assertEqual(failed["cells"][2][4], 6)
        later = policy.advance([failed], "reset", STOP, None, self.past, self.past)
        self.assertEqual(later["action"], "reject")

    def test_reject_nonpositive_a_and_rollback_on_cumulative_equality(self):
        for z in (0, -1):
            event = policy.advance(self.path, "inherit", GO, None, self.past,
                                   [block(z), block(100), block(200)])
            self.assertEqual(event["action"], "reject")
            self.assertEqual(event["retained"], STOP)
            self.assertEqual(event["cells"][2][4], 0)
        fresh = [block(5), block(-5, x=4, y=0), block(11, y=-1)]
        event = policy.advance(self.path, "inherit", GO, None, self.past, fresh)
        self.assertEqual(event["action"], "rollback")
        self.assertEqual(event["retained"], STOP)
        self.assertEqual(event["gains"], [10, -10, 22])
        # A and C used the incumbent. Only the provisional trial in B used GO.
        self.assertEqual(event["cells"], [[2, 4, -2, 22, 0, 0, 22],
                                          [2, 8, 0, -10, 2, 10, 0],
                                          [2, 4, 6, 10, 0, 0, 10]])

    def test_no_future_cost_in_fit_or_admission(self):
        old = deepcopy((self.path, self.past))
        events = [policy.advance(self.path, "inherit", GO, None, self.past,
                                 [block(5), block(-4), block(z)]) for z in (-9000, 9000)]
        for event in events:
            self.assertEqual(event["action"], "accept")
            self.assertEqual(event["retained"], GO)
            self.assertEqual(event["incumbent"], policy.fit(STOP, self.past))
            self.assertEqual(event["proposal"], policy.fit(GO, self.past))
        self.assertNotEqual(events[0]["gains"][2], events[1]["gains"][2])
        self.assertNotEqual(events[0]["cells"], events[1]["cells"])
        self.assertEqual(old, (self.path, self.past))
        sensitive = dict(GO, seed=[0, 0], direction=[0, 10])
        a = policy.advance(self.path, "inherit", sensitive, None, self.past, [block(-9999)]*3)
        b = policy.advance(self.path, "inherit", sensitive, None, self.past, [block(9999)]*3)
        self.assertEqual(a["proposal"], b["proposal"])
        self.assertEqual(a["proposal"]["step"], 0)
        self.assertEqual((a["action"], b["action"]), ("reject", "accept"))

    def test_reset_and_state_are_orthogonal_to_history(self):
        second = policy.advance(self.path, "inherit", GO, None, self.past, self.past)
        history = self.path+[second]
        for arm in policy.ARMS:
            previous = STOP if arm.startswith("reset") else GO
            self.assertEqual(policy.parent(history, arm), previous)
            failed = policy.advance(history, arm, None, "timeout", self.past*2, self.past)
            self.assertEqual(failed["before"], previous)
            self.assertEqual(failed["retained"], previous)
            question = state(policy.question(2, 3, arm, history, self.past*2))
            self.assertEqual(question["parent"], previous)
            self.assertEqual(question["current_step"], policy.fit(previous, self.past*2)["step"])
            self.assertEqual((question["path"], question["round"]), (2, 3))
            expected = [] if arm.endswith("_state") else [
                {key: e[key] for key in ("action", "cells", "gains")} for e in history]
            self.assertEqual(question["feedback"], expected)
        with self.assertRaises(ValueError):
            policy.parent([], "unknown")

    def test_window_and_delivery_integrity(self):
        for past, fresh in (([], self.past), (self.past, self.past[:2]),
                            (self.past, [*self.past[:2], Counter()]),
                            (self.past, [*self.past[:2], Counter({(2, 2, 2): 3})])):
            with self.assertRaises(ValueError):
                policy.advance(self.path, "inherit", GO, None, past, fresh)
        for proposal, error in ((None, None), (GO, "timeout")):
            with self.assertRaises(ValueError):
                policy.advance(self.path, "inherit", proposal, error, self.past, self.past)
        for generation, past in ((3, self.past), (2, self.past*2)):
            with self.assertRaises(ValueError):
                policy.question(1, generation, "inherit", self.path, past)


if __name__ == "__main__":
    unittest.main()
