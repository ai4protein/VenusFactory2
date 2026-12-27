import itertools
import random
import unittest

from agent.scientist.evidence_lab.vote_credit import Episode, Memory, METHODS, replay


def first(case, **changes):
    args = dict(number=case.number, slots=case.slots,
                differences=case.differences, votes=case.votes)
    return Episode(**(args | changes))


REFUSAL = Episode(1, 10, (1, -2, 5, 2), (False, False, True))


class VoteCreditTests(unittest.TestCase):
    def test_flip_matches_exhaustive_paths(self):
        for votes in itertools.product((False, True), repeat=3):
            for x in itertools.product((-1, 0, 1), repeat=4):
                e = Episode(1, 10, x, votes)
                payouts = [sum(x[1:k+1]) for k in range(4)]
                for j in range(3):
                    stop = next((t for t in range(j+1, 3) if not votes[t]), 3)
                    self.assertEqual(e.hindsight[j], max(payouts[j+1:])-payouts[j])
                    self.assertEqual(e.continuation[j], payouts[stop]-payouts[j])
                    self.assertLessEqual(e.continuation[j], e.hindsight[j])
                    if j < e.reached:
                        k = j if votes[j] else stop
                        self.assertEqual(e.flip(j), (k, payouts[k] - payouts[e.used]))
                    else:
                        with self.assertRaises(ValueError):
                            e.flip(j)
                self.assertEqual(e.continuation[2], e.hindsight[2])

    def test_missed_opportunity_can_cost_hits(self):
        self.assertEqual(REFUSAL.hindsight[0], 5)
        self.assertEqual(REFUSAL.flip(0), (1, -2))
        self.assertEqual(first(REFUSAL, votes=(False, True, True)).flip(0), (3, 5))

    def test_false_retention_and_rollback(self):
        e = first(REFUSAL, votes=(True, True, False))
        self.assertEqual(e.flip(2), (3, 2))
        self.assertEqual(first(e, votes=(True, True, True)).flip(2), (2, -2))

    def test_zeros_keep_original(self):
        m = Memory(10)
        for f in METHODS:
            for q in (True, False):
                self.assertIs(m.advise(f, (1,), q).advance, q)
        e = first(REFUSAL, differences=(1, 0, 0, 0))
        decision = m.complete(e).advise("continuation", (3,), False)
        self.assertEqual((decision.advance, decision.matches, decision.value), (False, 1, 0))

    def test_gate_does_not_train_on_shadow_decisions(self):
        m = Memory(10).complete(REFUSAL)
        self.assertFalse(m.advise("continuation", (2,), False).advance)
        self.assertTrue(m.advise("hindsight", (2,), False).advance)
        self.assertEqual(m.advise("continuation", (1, -2), False).matches, 0)
        self.assertEqual(m.advise("continuation", (1,), True).matches, 0)

    def test_no_peek_and_at_most_one_change(self):
        trained = Memory(10).complete(first(REFUSAL, differences=(1, 1, -4, 0)))
        for votes in ((False, False, False), (False, True, True)):
            for data in ((1, 6, -7, 8), (1, -8, 0, 0)):
                e = Episode(2, 10, data, votes)
                for decision in replay(trained, e):
                    self.assertEqual(decision.changed, 0)
                    self.assertEqual(len(decision.advice), 1)
                    self.assertEqual((decision.used, decision.gain), e.flip(0))

    def test_prior_rotation_changes_matching_not_margins(self):
        m = Memory(10, (REFUSAL, Episode(2, 10, (-2, 3, 1, 0), (False, False, False))))
        self.assertEqual(m.advise("stage_continuation", (2,), False).value, 1)
        r = m.advise("rotated", (2,), False)
        self.assertEqual((r.rotation_changed, r.value_changed, r.value), (True, True, 3))
        self.assertEqual(m.advise("rotated", (-1,), False).value, -2)
        missing = m.advise("rotated", (0,), False)
        self.assertTrue(missing.rotation_changed)
        self.assertFalse(missing.value_changed)
        self.assertEqual(missing.matches, 0)

    def test_monotone_decisions(self):
        rng = random.Random(21)
        m = Memory(10)
        for i in range(90):
            e = Episode(i+1, 10, tuple(rng.randint(-4,4) for _ in range(4)),
                        tuple(bool(rng.randrange(2)) for _ in range(3)))
            w, v, s, t, _ = replay(m, e)
            self.assertLessEqual(w.used, v.used)
            self.assertLessEqual(s.used, t.used)
            m = m.complete(e)

    def test_reject_inconsistent_budget_or_sequence(self):
        m = Memory(10).complete(REFUSAL)
        for c in [REFUSAL, first(REFUSAL, number=3), first(REFUSAL, number=2, slots=11), None]:
            with self.assertRaises(ValueError):
                m.complete(c)
            with self.assertRaises(ValueError):
                replay(m, c)

    def test_reject_incomplete_and_malformed_evidence(self):
        for kw in (dict(votes=(True, False)), dict(votes=(1, True, True)),
                   dict(differences=(1, 2, 3)), dict(differences=(1, 2, 3, 11)),
                   dict(slots=False), dict(number=0)):
            with self.assertRaises(ValueError):
                first(REFUSAL, **kw)
        for choice in [("x", (1,), True), ("continuation", (1,), 0),
                       ("continuation", (11,), True), ("continuation", (1, 2, 3, 4), True)]:
            with self.assertRaises(ValueError):
                Memory(10).advise(*choice)
        for j in (False, 1, -1):
            with self.assertRaises(ValueError):
                REFUSAL.flip(j)
