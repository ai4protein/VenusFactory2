import random
import unittest

from agent.scientist.evidence_lab.ranking_duel import (
    ARMS, EMPTY, JOINT, Learner, Memory, Pool, Probe, Rule,
)


def pools(n):
    rng = random.Random(872)
    for _ in range(n):
        yield Pool(tuple(zip(*(rng.sample(range(8), 8) for _ in range(6)))))


class TestRankingDuel(unittest.TestCase):
    def setUp(self):
        self.high, self.same, self.close, *_, self.tie = pools(122)

    def test_opt_out_of_probe(self):
        decision = Learner().decide(self.high)
        self.assertEqual(decision.read, (7, 0))
        self.assertEqual(decision.best_move.vote, 63)
        self.assertFalse(decision.probe)
        answer = decision.observe((0, 1))
        self.assertIsNone(answer.record)
        self.assertEqual(answer.learner.memory.records, ())
        self.assertEqual(answer.learner.stack, (JOINT, decision.draft))
        self.assertEqual(answer.learner.cue, (1, 4, 3, -1, -7, -4))
        self.assertEqual(decision.before, Learner())

    def test_duel_replaces_anchor(self):
        decision = Learner().decide(self.close)
        self.assertEqual(decision.selected.vote, 4)
        self.assertEqual(decision.application, (3, 5))
        self.assertEqual(decision.read, (5, 4))
        answer = decision.observe((0, 1))
        self.assertTrue(answer.record.mistake)
        self.assertEqual(answer.record.outcome, -1)
        self.assertEqual(answer.learner.cue, answer.record.signal)
        self.assertEqual(answer.learner.memory.records, (answer.record,))
        self.assertEqual(answer.learner.memory.vote("A", answer.record.contrast), -16)
        self.assertEqual(answer.learner.memory.vote("R", answer.record.contrast), 4)

    def test_tie_hold_orientation_and_freeze(self):
        d = Learner().decide(self.tie)
        self.assertEqual(d.read, (7, 2))
        self.assertEqual(d.selected.action, "H")
        v = d.observe((0, 1), freeze=True)
        self.assertEqual(v.record.outcome, 1)
        self.assertTrue(v.record.mistake)
        self.assertEqual(v.learner.cue, v.record.signal)
        self.assertEqual(v.learner.memory, Memory())
        self.assertEqual(v.learner.stack, (JOINT,))
        same = d.observe((1, 1))
        self.assertEqual(same.learner.cue, EMPTY)
        self.assertFalse(same.record.mistake)
        self.assertEqual(same.record.outcome, 0)

    def test_never_always_and_collapse(self):
        self.assertTrue(Learner().decide(self.high, arm="always").probe)
        self.assertFalse(Learner().decide(self.close, arm="never").probe)
        self.assertFalse(Learner().decide(self.close, arm="always", allow=False).probe)
        d = Learner().decide(self.same, arm="always")
        self.assertFalse(d.probe)
        self.assertIsNone(d.best_move)
        self.assertEqual(d.read, (6, 3))

    def test_restore_a_real_version(self):
        learner = Learner()
        seen = 0
        for p in pools(300):
            d = learner.decide(p)
            answer = d.observe((0, 1))
            if d.selected.action == "R":
                self.assertEqual(answer.learner.stack, learner.stack[:-1])
                self.assertEqual(d.after[-1], learner.stack[-2])
                seen += 1
            self.assertNotIn("R", [x.action for x in learner.decide(p, arm="no_return").options])
            learner = answer.learner
        self.assertGreater(seen, 1)

    def test_conditional_map_changes_draft(self):
        prior = (1,) * 6
        record = Probe("A", prior, (3, 2, -2, 5, -1, 3), -1, False)
        m = Memory((record,))
        self.assertNotEqual(m.draft(prior), m.draft(prior, conditional=False))
        self.assertEqual(m.draft(EMPTY), m.draft(EMPTY, conditional=False))
        self.assertEqual(m.draft((-1,)*6), m.draft((-1,)*6, conditional=False))
        self.assertEqual(Memory().draft(EMPTY).weights, (12, 36, 12, 18, 6, 36))

    def test_only_two_binary_inputs(self):
        d = Learner().decide(self.close)
        for bad in ((0, 1, 0), (True, 1), (0, 0.0), (2, 0), [1, 1], None):
            with self.assertRaises(ValueError):
                d.observe(bad)
        for function in (lambda: Learner(cue=(8,)*6),
                         lambda: Learner(stack=()),
                         lambda: Learner(stack=(Rule((20,)*6),)),
                         lambda: Learner().decide(self.tie, arm="ghost"),
                         lambda: Learner().decide(self.tie, allow=1),
                         lambda: Memory((0,)),
                         lambda: Probe("H", EMPTY, EMPTY, 0, True),
                         lambda: Probe("A", EMPTY, EMPTY, 1, True)):
            with self.assertRaises(ValueError):
                function()

    def test_all_arms_standardized(self):
        for arm in ARMS:
            learner = Learner()
            for p in pools(120):
                d = learner.decide(p, arm=arm)
                self.assertEqual(len(set(d.read)), 2)
                self.assertEqual(sum(d.draft.weights), 120)
                self.assertNotEqual(d.application[0], d.application[1])
                self.assertEqual(len(set(o.runner for o in d.options)), len(d.options))
                self.assertEqual(d.probe, d.anchor not in d.read)
                learner = d.observe((0, 1)).learner
