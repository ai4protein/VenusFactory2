"""Synthetic tests of the serialized offline bibliography reviewer."""
from dataclasses import FrozenInstanceError, replace
from itertools import product
import unittest

from agent.scientist.evidence_lab.bibliography_review import (
    BibliographyReviewer, Outcome, PairedHits, Strategy, Vote,
)
from agent.scientist.evidence_lab.sequential_review import Policy


U = 30240
STAGES = ("trial", "monitor", "follow_up")
RULE = Policy(((1,), (0, 1), (0, 0, 1)), penalty=(0, 0, 0))
INITIAL = Strategy("a"*64, RULE)
OTHER = Strategy("b"*64, Policy(((2,), (0, 3), (0, 0, 4)),
                                cuts=(2*U, 0, 0), penalty=(0, 0, 0)))


def case(n):
    return f"{n:064x}"


def hits(change, slots=100):
    return PairedHits(slots, max(change, 0), max(-change, 0))


def complete(reviewer, n, candidate, a, b, c, d):
    reviewer.propose(case(n), reviewer.incumbent.fingerprint, candidate, hits(a))
    reviewer.observe(case(n), "trial", hits(b))
    reviewer.observe(case(n), "monitor", hits(c))
    return reviewer.observe(case(n), "follow_up", hits(d))


def snapshot(reviewer):
    return reviewer.incumbent, reviewer.policy, reviewer.outcomes, reviewer.vote


class OfflineReviewTests(unittest.TestCase):
    def rejected(self, reviewer, operation, *args):
        before = snapshot(reviewer)
        with self.assertRaises(ValueError):
            operation(*args)
        self.assertEqual(snapshot(reviewer), before)

    def test_exact_budgets_and_types(self):
        for width in range(1, 11):
            for slots in [5*width]+[20*width*r for r in range(1, 6)]:
                self.assertEqual(PairedHits(slots, 2, 3).gain*slots, -3024000)
                self.assertEqual(PairedHits(slots, slots, 0).gain, 3024000)
                self.assertEqual(PairedHits(slots, slots, slots).gain, 0)
        for args in ((0, 0, 0), (-1, 0, 0), (11, 1, 1), (True, 1, 0),
                     (5.0, 0, 1), (5, -1, 0), (5, 1, -1), (5, 6, 1),
                     (5, 1, 6), (5, True, 1), (5, 2, False), (5, 1, 1.0)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                PairedHits(*args)
        for bad in (None, 1, "A"*64, "a"*63, "a"*65, "z"*64, "b"*64+"\n"):
            with self.assertRaises(ValueError):
                Strategy(bad, RULE)
        with self.assertRaises(ValueError):
            Strategy(case(1), object())
        with self.assertRaises(ValueError):
            BibliographyReviewer(RULE)

    def test_next_block_assignment_and_realized_payoff(self):
        for a, b, c, d in product((0, 1), (-1, 1), (-1, 1), (-2, 2)):
            reviewer = BibliographyReviewer(INITIAL)
            vote = reviewer.propose(case(1), INITIAL.fingerprint, OTHER, hits(a))
            values = (a, b, c, d)
            yes = tuple(x > 0 for x in values[:3])
            reached = (yes+(False,)).index(False)
            for j, stage in enumerate(STAGES):
                self.assertIsInstance(vote, Vote)
                self.assertEqual(reviewer.vote, vote)
                self.assertEqual(vote.next_stage, stage)
                self.assertEqual(vote.review.prefix, tuple(v*U for v in values[:j+1]))
                self.assertEqual(vote.review.votes, yes[:j+1])
                assigned = OTHER if j < reached else INITIAL
                self.assertEqual(vote.assigned, assigned.fingerprint)
                self.assertEqual(reviewer.incumbent, INITIAL)
                self.assertEqual(reviewer.outcomes, ())
                vote = reviewer.observe(case(1), stage, hits(values[j+1]))
            self.assertIsInstance(vote, Outcome)
            self.assertEqual(vote.status, ("refuse", "withdraw", "restore", "retain")[reached])
            self.assertEqual(vote.result.realized, sum(values[1:reached+1])*U)
            self.assertEqual(vote.result.realized+sum(vote.result.losses.values()),
                             max(0, b, b+c, b+c+d)*U)
            self.assertEqual(vote.installed, (OTHER if reached == 3 else INITIAL).fingerprint)
            self.assertEqual(reviewer.incumbent.fingerprint, vote.installed)
            self.assertEqual(reviewer.outcomes, (vote,))
            self.assertIsNone(reviewer.vote)

    def test_refusal_requires_complete_shadow_and_retention_refits_both_cases(self):
        reviewer = BibliographyReviewer(INITIAL)
        vote = reviewer.propose(case(1), INITIAL.fingerprint, OTHER, hits(-1))
        for name, delta in zip(STAGES, (2, 2, 1), strict=True):
            self.assertEqual(vote.assigned, INITIAL.fingerprint)
            self.assertEqual(reviewer.policy, RULE)
            self.rejected(reviewer, reviewer.propose, case(2), INITIAL.fingerprint, None)
            self.rejected(reviewer, reviewer.propose, case(2), INITIAL.fingerprint, OTHER, hits(1))
            vote = reviewer.observe(case(1), name, hits(delta))
        self.assertEqual(vote.status, "refuse")
        self.assertEqual(vote.result.realized, 0)
        self.assertEqual(vote.result.losses["missed_trial"], 5*U)
        self.assertEqual(reviewer.policy, replace(RULE, cuts=(-U-1, 0, 0)))
        old_policy = reviewer.policy
        retained = complete(reviewer, 2, OTHER, 1, 1, 1, -4)
        self.assertEqual(retained.status, "retain")
        self.assertEqual(retained.result.review.policy, old_policy)
        self.assertEqual(retained.result.losses["missed_restore"], 4*U)
        self.assertEqual(reviewer.incumbent, OTHER)
        # The first offer lowers the entry cut. The latest harmful follow-up
        # raises the final cut in the units of the newly installed rule.
        self.assertEqual(reviewer.policy, replace(OTHER.rule, cuts=(-2*U-1, 0, 4*U)))
        self.assertEqual(reviewer.outcomes[0], vote)
        self.assertEqual(vote.result.review.policy, RULE)

    def test_wrong_restoration_and_hypothetical_restoration(self):
        reviewer = BibliographyReviewer(INITIAL)
        restored = complete(reviewer, 1, OTHER, 1, 2, -1, 5)
        self.assertEqual(restored.status, "restore")
        self.assertEqual(restored.result.realized, U)
        self.assertEqual(restored.result.losses["wrong_restore"], 5*U)
        self.assertEqual(reviewer.incumbent, INITIAL)
        self.assertEqual(reviewer.policy, replace(RULE, cuts=(0, 0, -U-1)))
        again = complete(reviewer, 2, OTHER, 1, 2, -1, 5)
        self.assertEqual(again.status, "retain")
        self.assertEqual(again.result.realized, 6*U)
        self.assertEqual(reviewer.incumbent, OTHER)
        shadow = complete(BibliographyReviewer(INITIAL), 1, OTHER, -1, 2, -1, 5)
        self.assertEqual(shadow.result.review.votes, (False, True, False))
        self.assertEqual(shadow.status, "refuse")
        self.assertEqual(shadow.result.losses["wrong_restore"], 0)

    def test_stale_parent_and_version_binding(self):
        reviewer = BibliographyReviewer(INITIAL)
        complete(reviewer, 1, OTHER, 1, 1, 1, 2)
        self.assertEqual(reviewer.incumbent, OTHER)
        for proposal in (INITIAL, None, OTHER):
            self.rejected(reviewer, reviewer.propose, case(2), INITIAL.fingerprint, proposal)
        self.rejected(reviewer, reviewer.propose, case(2), INITIAL.fingerprint, INITIAL, hits(2))
        forged_parent = replace(OTHER, rule=RULE)
        forged_old = replace(INITIAL, rule=OTHER.rule)
        self.rejected(reviewer, reviewer.propose, case(2), OTHER.fingerprint, forged_parent)
        self.rejected(reviewer, reviewer.propose, case(2), OTHER.fingerprint, forged_old, hits(2))
        new = reviewer.propose(case(2), OTHER.fingerprint, INITIAL, hits(2))
        self.assertEqual(new.review.key.parent, OTHER.fingerprint)
        self.assertEqual(new.review.key.proposal, INITIAL.fingerprint)

    def test_missing_duplicate_and_reoffer(self):
        reviewer = BibliographyReviewer(INITIAL)
        parent = INITIAL.fingerprint
        complete(reviewer, 1, OTHER, 0, 2, 1, 1)
        policy = reviewer.policy
        self.assertNotEqual(policy, RULE)
        self.rejected(reviewer, reviewer.propose, case(2), parent, replace(OTHER, rule=RULE), hits(0))
        for n, candidate, status in ((2, None, "missing"), (3, replace(INITIAL), "duplicate")):
            self.rejected(reviewer, reviewer.propose, case(n), parent, candidate, hits(0))
            result = reviewer.propose(case(n), parent, candidate)
            self.assertEqual(result, Outcome(case(n), parent, parent if candidate else None,
                                             parent, status, None))
            self.assertIsNone(reviewer.vote)
            self.assertEqual(reviewer.policy, policy)
            self.rejected(reviewer, reviewer.propose, case(n), parent, OTHER, hits(0))
            self.rejected(reviewer, reviewer.observe, case(n), "trial", hits(0))
        self.assertEqual(complete(reviewer, 4, OTHER, 0, 2, 1, 1).status, "retain")
        self.assertEqual([r.case for r in reviewer.outcomes], [case(i) for i in range(1, 5)])

    def test_invalid_transition_is_atomic(self):
        reviewer = BibliographyReviewer(INITIAL)
        parent = INITIAL.fingerprint
        for args in (("bad", parent, OTHER, hits(1)), (case(1), 1, OTHER, hits(1)),
                     (case(1), parent, OTHER), (case(1), parent, RULE, hits(1)),
                     (case(1), parent, OTHER, (5, 1, 0))):
            self.rejected(reviewer, reviewer.propose, *args)
        self.rejected(reviewer, reviewer.observe, case(1), "trial", hits(1))
        original = reviewer.propose(case(1), parent, OTHER, hits(1, 5))
        self.rejected(reviewer, reviewer.propose, case(1), parent, OTHER, hits(1, 5))
        for stage in STAGES:
            for wrong in (None, 1, "", "preliminary", *STAGES):
                if wrong != stage:
                    self.rejected(reviewer, reviewer.observe, case(1), wrong, hits(1, 5))
            for name, evidence in ((case(2), hits(1, 5)), ("bad", hits(1, 5)),
                                   (case(1), hits(2, 10)), (case(1), None), (case(1), 1)):
                self.rejected(reviewer, reviewer.observe, name, stage, evidence)
            result = reviewer.observe(case(1), stage, hits(1, 5))
        self.assertEqual(result.status, "retain")
        self.assertEqual(result.result.gains, (20*U,)*3)
        self.assertEqual(original.review.prefix, (20*U,))
        self.rejected(reviewer, reviewer.observe, case(1), "follow_up", hits(1, 5))
        self.rejected(reviewer, reviewer.propose, case(1), OTHER.fingerprint, None)
        with self.assertRaises(FrozenInstanceError):
            original.assigned = parent
        with self.assertRaises(FrozenInstanceError):
            result.status = "restore"

    def test_sequences_do_not_share_feedback(self):
        left, right = BibliographyReviewer(INITIAL), BibliographyReviewer(INITIAL)
        complete(left, 1, OTHER, 0, 1, 1, 1)
        self.assertEqual(snapshot(right), (INITIAL, RULE, (), None))
        complete(right, 1, OTHER, 0, -1, -1, -1)
        a = left.propose(case(2), INITIAL.fingerprint, OTHER, hits(0))
        b = right.propose(case(2), INITIAL.fingerprint, OTHER, hits(0))
        self.assertEqual(a.assigned, OTHER.fingerprint)
        self.assertEqual(b.assigned, INITIAL.fingerprint)
        frozen = snapshot(right)
        for stage in STAGES:
            left.observe(case(2), stage, hits(1))
        self.assertEqual(left.incumbent, OTHER)
        self.assertEqual(snapshot(right), frozen)


if __name__ == "__main__":
    unittest.main()
