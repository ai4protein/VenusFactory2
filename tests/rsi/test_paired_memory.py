"""The same numerical comparisons serve as known-answer tests of delayed feedback."""

from dataclasses import FrozenInstanceError, replace
from decimal import Decimal, localcontext
from itertools import product
import json
import unittest

from agent.scientist.evidence_lab.paired_memory import (
    Decision,
    Lineage,
    Memory,
    Program,
    Question,
    UNIT,
    _round_se,
)


def packet(*x):
    return tuple((t,) * 4 for t in x)


def question(k=1, slot=0, third=True):
    methods, before, after = ((5, 6, 7), packet(500, 400, 200), packet(500, 600, 350))
    stop = 3 if third else 2
    return Question(k, slot, methods[:stop], before[:stop], after[:stop])


def algorithm(**edits):
    return Program(
        dict(partition="r", credit="y", weight=1, choose=["ifpos", "n", "m", "d"], approve="d") | edits
    )


class MemoryTests(unittest.TestCase):
    def test_views_are_paired(self):
        q = question()
        self.assertEqual(q.view(1), (-100, 100, 0, UNIT, 0, 0, -150, UNIT, 500))
        self.assertEqual(q.view(2), (-300, -150, 0, 0, UNIT, UNIT, 100, UNIT, 500))
        self.assertEqual(algorithm().approve(q), (0, 100, -150))
        self.assertEqual(question(third=False).view(1)[6:8], (0, 0))
        self.assertEqual(algorithm().approve(question(third=False)), (0, 100))

    def test_exact_standard_error_including_half_ties(self):
        with localcontext() as ctx:
            ctx.prec = 60
            for d in product((-UNIT, -6, -2, 0, 1, 6, UNIT), repeat=4):
                mu = Decimal(sum(d)) / 4
                expect = round((sum((x - mu) ** 2 for x in d) / 12).sqrt())
                self.assertEqual(_round_se(d), expect)

    def test_later_rewards_can_reverse_but_cannot_rewrite_choices(self):
        state = Memory(algorithm())
        decision = state.decide((question(),))
        self.assertEqual(decision[0].action, 1)
        restored = state.learn(decision, ((500, 300, 700),))
        stayed = state.learn(decision, ((500, 300, 200),))
        q = (question(2),)
        self.assertEqual([s.decide(q)[0].action for s in (restored, stayed, state)], [2, 0, 1])
        self.assertEqual(state.decide((question(),)), decision)
        self.assertEqual(len(state.table), 0)
        with self.assertRaises(FrozenInstanceError):
            decision[0].scores = (0, 0, 0)

    def test_tied_priority_and_error_only_weight(self):
        m = Memory(algorithm(weight=["ifpos", "j", 1, 0]))
        a = m.decide((question(),))
        good = m.learn(a, ((200, 700, 100),))
        self.assertEqual(good.decide((question(2),))[0].action, 1)
        bad = m.learn(a, ((500, 300, 500),))
        self.assertEqual(bad.decide((question(2),))[0].action, 0)
        q = question()
        self.assertEqual(Decision(q, (0, 0, 0)).action, 0)
        self.assertEqual(Decision(q, (0, 10, 10)).action, 1)
        self.assertEqual(Decision(q, (0, 9, 10)).action, 2)

    def test_one_journal_mass_and_wave_exchangeability(self):
        m = Memory(algorithm())
        one = m.decide((question(),))
        single = m.learn(one, ((500, 200, 800),))
        five = m.decide(tuple(question(slot=j) for j in range(5)))
        self.assertEqual(m.learn(five, ((500, 200, 800),) * 5), single)
        qs = (question(), question(2), question(3))
        outcomes = ((100, 500, 200), (800, 500, 100), (500, 400, 700))
        left = m.learn(m.decide(qs), outcomes)
        right = m.learn(m.decide(qs[::-1]), outcomes[::-1])
        self.assertEqual(left, right)
        self.assertEqual(left.decide((question(4),))[0].scores, (0, 0, -133))

    def test_role_memory_can_transfer_to_unseen_pairs(self):
        state = Memory(algorithm(choose="h"))
        prior = state.learn(state.decide((question(),)), ((300, 200, 700),))
        novel = replace(question(2), methods=(11, 12, 13))
        self.assertEqual(prior.decide((novel,))[0].scores, (0, -100, 400))

    def test_reject_duplicates_replay_and_tampering(self):
        state = Memory(algorithm())
        (d,) = state.decide((question(),))
        y = ((500, 300, 700),)
        updated = state.learn((d,), y)
        with self.assertRaises(ValueError):
            updated.learn((d,), y)
        with self.assertRaises(ValueError):
            updated.decide((question(slot=9),))
        with self.assertRaises(ValueError):
            state.decide((question(), question()))
        with self.assertRaises(ValueError):
            state.learn((replace(d, scores=(0, 50, 10)),), y)
        for reward in ((), ((10, True, 10),), ((0, 0, -1),), ((0, 10),), ((10, 11, UNIT + 1),)):
            with self.assertRaises(ValueError):
                state.learn((d,), reward)

    def test_question_boundaries(self):
        for edits in (
            dict(methods=(5, 5, 3)),
            dict(slot=False),
            dict(audit=packet(10, 20)),
            dict(unit=-1),
            dict(audit=[1, 2, 3]),
            dict(origin=packet(0, UNIT + 1, 0)),
        ):
            with self.assertRaises(ValueError):
                replace(question(), **edits)
        with self.assertRaises(ValueError):
            question(third=False).view(2)
        with self.assertRaises(TypeError):
            replace(question(), terminal=packet(1, 2, 3))

    def test_expression_access_by_stage(self):
        base = algorithm().export()
        src = {k: json.dumps(v) for k, v in base.items()}
        self.assertEqual(Program.decode(src), algorithm())
        for name in ("approve", "choose", "partition"):
            for marker in "yzuvjt":
                with self.assertRaises(ValueError):
                    Program.decode(src | {name: marker})
        for name in ("approve", "partition"):
            with self.assertRaises(ValueError):
                Program.decode(src | {name: "m"})
        for text in [
            "true",
            "null",
            "[]",
            "1e20",
            "1e-8",
            "Infinity",
            "NaN",
            "9",
            '["open","d"]',
            '{"x":1,"x":2}',
            "[" * 1500,
            "d" * 3000,
            "__import__",
        ]:
            with self.assertRaises(ValueError):
                Program.decode(src | dict(choose=text))
        with self.assertRaises(ValueError):
            Program.decode(dict(src, extra="1"))
        for edits in [dict(choose=True), dict(credit=["neg", 1]), dict(partition="slot")]:
            with self.assertRaises(ValueError):
                Program(base | edits)


class LineageTests(unittest.TestCase):
    def test_self_approval_is_impossible(self):
        root = algorithm(approve=-1)
        pending = algorithm(approve=1)
        old = Lineage.start(root)
        q = replace(question(third=False), methods=(0, 1))
        new, act, scores = old.consider(pending, q)
        self.assertEqual((act, scores), ("keep", (0, -UNIT)))
        self.assertEqual(old.current, new.current)
        self.assertEqual(new.turn, 1)

    def test_new_observations_can_trigger_an_actual_rollback(self):
        p, q, r = algorithm(), algorithm(credit=1), algorithm(credit=-1)
        first = Lineage.start(p)
        evidence = Question(12, 0, (0, 1), packet(300, 700), packet(300, 700))
        active, act, _ = first.consider(q, evidence)
        self.assertEqual((act, active.current), ("install", (1, q)))
        before = packet(700, 400, 300)
        after = packet(100, 200, 800)
        stale = Question(12, 1, (1, 2, 0), before, before)
        fresh = replace(stale, audit=after)
        stable, retain, _ = active.consider(r, stale)
        reverted, restore, _ = active.consider(r, fresh)
        self.assertEqual((retain, stable.current), ("keep", (1, q)))
        self.assertEqual((restore, reverted.current), ("restore", (0, p)))
        self.assertIsNone(reverted.previous)
        self.assertEqual(active.previous, (0, p))
        with self.assertRaises(ValueError):
            active.consider(q, fresh)
        with self.assertRaises(ValueError):
            active.consider(r, replace(fresh, methods=(0, 2, 1)))

    def test_new_actor_failure_repeat_and_prior(self):
        p = algorithm(approve=1)
        q = algorithm(approve="r")
        old = Lineage.start(p)
        old, label, _ = old.consider(None, None)
        self.assertEqual(label, "failed")
        old, label, _ = old.consider(p, None)
        self.assertEqual(label, "repeat")
        active, install, _ = old.consider(q, replace(question(third=False), methods=(0, 3)))
        self.assertEqual(install, "install")
        equal = packet(300, 400, 400)
        with self.assertRaises(ValueError):
            active.consider(p, replace(question(), methods=(3, 4, 0)))
        with self.assertRaises(ValueError):
            active.consider(p, Question(99, 0, (3, 4, 0), equal, equal))
        restored, act, scores = active.consider(p, Question(1, 0, (3, 4, 0), equal, equal))
        self.assertEqual((scores, act), ((0, None, UNIT), "restore"))
        self.assertEqual(restored.turn, 4)
        self.assertEqual(restored.current, (0, p))
        with self.assertRaises(ValueError):
            Lineage(((0, p), (1, p)), 1)
        with self.assertRaises(ValueError):
            Lineage(((0, q), (2, p)), 1)


if __name__ == "__main__":
    unittest.main()
