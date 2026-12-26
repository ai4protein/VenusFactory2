"""Synthetic temporal and authority tests for the two nested decisions."""
from collections import Counter
from itertools import product
import json
import unittest

from scripts.evidence_lab.run_direct_review import policy


def program(gate=0, judge=(0, 50, 0)):
    # h=x=0 in the lifecycle fixtures. Axis changes cannot move the decision.
    return dict(seed=[0, gate, 0, 100, 0, -100, 0], axis=[1, 0, 0, 0, 0, 0, 0],
                judge=list(judge))


def answer(p):
    return json.dumps(dict(hypothesis="h", rationale="r", falsifier="f", program=json.dumps(p)))


def block(y=0, z=0, n=1152):
    sample = Counter({(0, 0, y, z): n})
    if n < 1152:
        sample[0, 0, 0, 0] += 1152-n
    return sample


def initial(p, arm="learn"):
    return policy.advance([], arm, p, None, [], [block()]*3)


class DirectRules(unittest.TestCase):
    def test_nested_schema_bounds_including_duplicates(self):
        bounds = dict(seed=[(0, 1200), (-3000, 3000), (-3000, 3000), (0, 100),
                            (0, 1200), (-3000, 3000), (-3000, 3000)],
                      axis=[(-1200, 1200)]*7, judge=[(-100, 100), (0, 100), (-100, 100)])
        for name, limits in bounds.items():
            for i, (low, high) in enumerate(limits):
                for value in (low, high):
                    p = program()
                    p[name][i] = value
                    self.assertEqual(policy.parse(answer(p)), p)
                for value in (low-1, high+1, False, 1.0, "1"):
                    p = program()
                    p[name][i] = value
                    with self.subTest(name=name, i=i, v=value), self.assertRaises(ValueError):
                        policy.parse(answer(p))
            for bad in (None, [], program()[name]+[1]):
                with self.assertRaises(ValueError):
                    policy.parse(answer(dict(program(), **{name: bad})))
        fields = json.loads(answer(program()))
        repeated = '{"judge":[1,1,1],'+fields["program"][1:]
        for bad in (answer(dict(program(), unexpected=[])), answer(dict(program(), axis=[0]*7)),
                    json.dumps(dict(fields, program=repeated)), json.dumps(dict(fields, program={})),
                    json.dumps(dict(fields, rationale=" ")), json.dumps(dict(fields, extra="x")),
                    '{"hypothesis":"duplicate",'+answer(program())[1:], "{}", "[]"):
            with self.assertRaises(ValueError):
                policy.parse(bad)

    def test_strict_thresholds_prior_terms_and_disagreement_penalties(self):
        # Negative prior reverses the first decision at equality.
        rule = [100, 0, 100, 50, 100, 0, 100]
        self.assertEqual(policy.act(rule, -900, 1000, 3000), (False, False))
        self.assertEqual(policy.act(rule, -899, 1000, 1000), (True, True))
        self.assertEqual(policy.act(rule, 600, 0, -1000), (True, False))
        self.assertEqual(policy.act(rule, 601, 0, -1000), (True, True))
        self.assertEqual(policy.act(rule, 200, -100, 1000), (False, False))
        self.assertEqual(policy.act(rule, 201, -100, 1000), (True, True))
        self.assertEqual(policy.act(policy.START, 0, 1000, -1000), (True, False))
        self.assertEqual(policy.verdict([5, 80, 1], 5, 100), "reject")
        self.assertEqual(policy.verdict([5, 80, 1], 6, -19), "rollback")
        self.assertEqual(policy.verdict([5, 80, 1], 6, -18), "accept")

    def test_refusal_trial_and_withdrawal_losses_reconcile(self):
        with self.assertRaises(ValueError):
            policy.costs(0, 1, 1, False, True)
        for y, z in product((-1000, 0, 2000), repeat=2):
            for b, c in ((False, False), (True, False), (True, True)):
                vector = policy.costs(0, y, z, b, c)
                self.assertEqual(sum(vector), max(y, 0)+max(z, 0)-b*y-c*z)
        sample = Counter({(-1, 0, 1000, 2000): 2, (0, 0, -1000, 1000): 1,
                          (-1, 1000, -2000, 3000): 3, (2, 1000, 1000, -1000): 4,
                          (0, 1000, -1000, -1000): 1})
        cells = policy.summarize([policy.START], [sample])
        self.assertEqual(cells, [[2, 0, 0, 2000, 4000, 0, 0, 0, 0],
                                 [1, 0, 0, 0, 1000, 0, 0, 0, 0],
                                 [3, 3, 0, 0, 0, 6000, 0, 9000, 0],
                                 [5, 5, 4, 0, 0, 1000, 4000, 0, 1000]])
        self.assertEqual(policy.loss(policy.START, sample), sum(sum(row[3:8]) for row in cells))

    def test_step_ties_clipping_and_single_round_calibration(self):
        p = dict(program(), axis=[1200, 1000, 0, -100, 0, -1200, 1200])
        self.assertEqual(policy.position(p, 2), [1200, 2000, 0, 0, 0, -2500, 2400])
        self.assertEqual(policy.position(p, -2), [0, -2000, 0, 100, 0, 2300, -2400])
        self.assertEqual(policy.position(p, 0, common=True), policy.START)
        for j in (True, 3, 0.0):
            with self.assertRaises(ValueError):
                policy.position(p, j)
        p = dict(program(), axis=[0, 1000, 0, 0, 0, 0, 0])
        self.assertEqual(policy.fit(p, Counter()), dict(step=0, scores=None, rule=p["seed"]))
        self.assertEqual(policy.fit(p, block())["step"], 0)
        history = [block(-10000, -10000)]*3+[block(1000, 1000)]*3
        selection = policy.fit(p, policy.last_batch(history))
        self.assertEqual(selection["step"], -1)
        self.assertEqual(selection["scores"], [6912000, 0, 6912000, 0, 6912000])
        self.assertEqual(policy.fit(p, sum(history, Counter()))["step"], 0)


class DirectAuthority(unittest.TestCase):
    def test_parent_judge_decides_even_when_candidate_disagrees(self):
        first = program(judge=(50, 50, 0))
        offer = program(-1, (-100, 100, -100))
        fresh = [block(1000, 1000, 46), block(1000, 1000), block(1000, 1000)]
        for arm in ("learn", "reset", "fixed", "state"):
            event = initial(first, arm)
            self.assertEqual(event["action"], "initialize")
            self.assertEqual(event["proposed"], first)
            self.assertEqual(event["retained"]["judge"], [0, 50, 0] if arm == "fixed" else first["judge"])
            next_event = policy.advance([event], arm, offer, None, [block()]*3, fresh)
            self.assertEqual(next_event["gains"], [40, 1000, 1000])
            if arm == "fixed":
                self.assertEqual(next_event["action"], "accept")
                self.assertEqual(next_event["retained"], dict(offer, judge=[0, 50, 0]))
            else:
                self.assertEqual(next_event["action"], "reject")
                self.assertEqual(next_event["retained"], first)
        self.assertEqual(first["judge"], [50, 50, 0])
        self.assertEqual(offer["judge"], [-100, 100, -100])

    def test_c_only_diagnoses_wrong_reject_accept_or_rollback(self):
        first = initial(program())
        offer = program(-1, (100, 0, 100))
        # Within each row, only the final batch changes. One sign is a costly choice.
        for a, b, expected, trials in ((0, 1000, "reject", 0), (1000, 1000, "accept", 2),
                                       (1000, -1000, "rollback", 1)):
            events = []
            for c in (-1000, 1000):
                fresh = [block(a, a), block(b, b), block(c, c)]
                event = policy.advance([first], "learn", offer, None, [block()]*3, fresh)
                self.assertEqual(event["action"], expected)
                self.assertEqual(event["gains"], [a, b, c])
                self.assertEqual(event["deltas"], [v*2304 for v in (a, b, c)])
                self.assertEqual(event["cells"][1][:3], [3456, 1152*trials, 1152*trials])
                self.assertEqual(event["retained"], offer if expected == "accept" else program())
                events.append(event)
            for key in ("before", "incumbent", "proposal", "action", "retained"):
                self.assertEqual(events[0][key], events[1][key])

    def test_child_judge_takes_effect_only_next_time_reset_and_state_differ(self):
        first = initial(program())
        child = program(-1, (50, 50, 0))
        second = policy.advance([first], "learn", child, None, [block()]*3, [block(1000, 1000)]*3)
        self.assertEqual(second["retained"], child)
        path, past = [first, second], [block()]*3+[block(1000, 1000)]*3
        fresh = [block(-1000, -1000, 46), block(-1000, -1000), block(-1000, -1000)]
        third = policy.advance(path, "learn", program(), None, past, fresh)
        self.assertEqual((third["gains"][0], third["action"]), (40, "reject"))
        for arm in ("learn", "state", "reset"):
            state = json.loads(policy.question(3, 3, arm, path, past).splitlines()[-1])
            self.assertEqual(state["parent"], program() if arm == "reset" else child)
            self.assertEqual(state["last_fit"], state["parent"]["seed"])
            self.assertEqual(state["feedback"], [] if arm == "state" else [
                {k: e[k] for k in ("action", "gains", "cells")} for e in path])
        self.assertEqual(policy.advance(path, "reset", None, "timeout", past, fresh)["retained"], program())

    def test_failure_fallback_including_g1_and_episode_alignment(self):
        fresh = [block(1000, 1000)]*3
        for path in ([], [initial(program(-1))]):
            prior = fresh*len(path)
            event = policy.advance(path, "learn", None, "timeout", prior, fresh)
            self.assertEqual(event["action"], "failed")
            self.assertEqual(event["retained"], program(-1) if path else policy.INITIAL)
            self.assertIsNone(event["proposal"])
            self.assertEqual(event["gains"], [0]*3)
        for p, e, past, blocks in ((None, None, [], fresh), (program(), "bad", [], fresh),
                                   (program(), None, fresh, fresh), (program(), None, [], fresh[:2]),
                                   (program(), None, [], [Counter()]*3)):
            with self.assertRaises(ValueError):
                policy.advance([], "learn", p, e, past, blocks)
        with self.assertRaises(ValueError):
            policy.advance([initial(program())], "learn", program(), None, [Counter()]*3, fresh)
        with self.assertRaises(ValueError):
            policy.parent([], "unknown")
        for g, path, prior in ((6, [{}]*5, fresh*5), (2, [], []), (1, [], fresh)):
            with self.assertRaises(ValueError):
                policy.question(1, g, "learn", path, prior)


if __name__ == "__main__":
    unittest.main()
