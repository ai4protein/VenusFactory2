"""Synthetic decisions covering ties, missing offers, repeats and authorization."""

from random import Random
import unittest
import scale_governance as g
import succession as s
from experience import ARMS
from trial import INITIAL, Lineage, Program, UNIT, Question


def program(k, rule):
    return Program(dict(INITIAL.export(), partition=k / 8, approve=rule))


def packets(offers, seed=19):
    rng = Random(seed)
    values = {}
    out = []
    for p in s.drafts(offers):
        card = tuple(tuple(rng.randrange(UNIT + 1) for _ in range(4)) for i in offers)
        out.append(values.setdefault(p, card))
    return tuple(out)


def ordered(offers):
    return tuple((((i + 1) * 10000,) * 4,) * 5 for i in range(len(offers) + 1))


def reviewers(offers):
    return dict.fromkeys(ARMS, s.drafts(offers)[3:5])


class TestGovernance(unittest.TestCase):
    def setUp(self):
        self.chain = tuple(program(i, "r" if i == 4 else 1) for i in range(1, 6))
        self.cards = ordered(self.chain)

    def test_legacy_agreement_all_strategies_and_lost_slots(self):
        rng = Random(971)
        plans = (None, INITIAL, *self.chain, program(6, "d"), program(7, ["sub", "d", "s"]))
        for i in range(80):
            attempt = tuple(rng.choice(plans) for _ in range(4))
            cards = packets(attempt, i)
            alien = packets(attempt, i + 500)
            for mode in s.GOVERNORS:
                foreign = alien if mode == "other" else None
                want = s.govern(i, attempt, cards, mode, foreign)
                got = g.path(i, attempt, foreign or cards, mode)
                self.assertEqual(got.decisions, want)
                self.assertEqual(got.before_last.current[0], want[-1].actor)

    def test_exposure_and_identical_judges(self):
        judge = reviewers(self.chain)
        native = g.path(80, self.chain, self.cards)
        self.assertEqual([r.action for r in native.decisions], ["install"] * 4 + ["restore"])
        actual = g.fifth(80, self.chain, self.cards, packets(self.chain), native, judge, "matched")
        self.assertEqual(actual["forced"]["matched"][0].after, 5)
        self.assertEqual(actual["forced"]["matched"][1].after, 3)
        self.assertEqual(actual["controls"]["suppressed"].after, 4)
        self.assertEqual(actual["controls"]["suppressed"].scores, actual["native"].scores)
        self.assertEqual(actual["controls"]["always"].after, 5)
        self.assertEqual(actual["controls"]["fixed"].after, 4)
        stat = g.authority(actual, "matched")
        self.assertEqual([stat[k] for k in ("exposed", "legal", "restore", "bound")], [1, 1, 1, 1])
        self.assertEqual(stat["differs"], dict.fromkeys(ARMS, 1))
        judge["matched"] = (self.chain[2], self.chain[2])
        with self.assertRaises(ValueError):
            g.fifth(80, self.chain, self.cards, self.cards, native, judge, "matched")

    def test_missing_or_repeated_fifth_is_forced_to_keep(self):
        for proposal in (None, self.chain[3]):
            offers = self.chain[:4] + (proposal,)
            cards = self.cards[:5] + (self.cards[4],)
            path = g.path(8, offers, cards)
            for kind in g.MODES:
                item = g.fifth(8, offers, cards, cards, path, reviewers(offers), "matched", kind)
                for arm in ARMS:
                    self.assertEqual([r.after for r in item["forced"][arm]], [4, 4])
                metrics = g.authority(item, "matched")
                self.assertEqual(
                    (metrics["exposed"], metrics["legal"], metrics["bound"]), (1, 0, 0)
                )

    def test_earlier_duplicate_cannot_install(self):
        offers = self.chain[:4] + (self.chain[2],)
        cards = self.cards[:5] + (self.cards[3],)
        path = g.path(7, offers, cards)
        item = g.fifth(7, offers, cards, cards, path, reviewers(offers), "reassigned")
        self.assertEqual(item["native"].available, (0, 2))
        self.assertEqual(item["native"].after, 3)
        self.assertEqual(item["controls"]["always"].after, 4)
        self.assertTrue(all(r.after != 5 for couple in item["forced"].values() for r in couple))
        with self.assertRaises(ValueError):
            g.path(7, offers, self.cards)

    def test_fifth_audit_replacement_holds_origin_fixed(self):
        cards = packets(self.chain)
        stack = g.path(7, self.chain, self.cards).before_last
        prior = None
        for mode in g.MODES:
            q = g.local_question(7, stack, self.chain[-1], self.cards, cards, mode)
            self.assertEqual(q.methods, (4, 5, 3))
            self.assertEqual(q.origin, tuple(self.cards[k][3] for k in q.methods))
            if prior is None:
                prior = q
            else:
                self.assertEqual(prior.origin, q.origin)
            if mode == "other":
                self.assertEqual(q.audit, tuple(cards[k][4] for k in q.methods))
            if mode == "origin":
                self.assertEqual(q.audit, q.origin)
        switched = tuple(c[:4] + ((0,) * 4,) for c in self.cards)
        self.assertEqual(
            g.path(7, self.chain, self.cards).decisions[:4],
            g.path(7, self.chain, switched).decisions[:4],
        )

    def test_exposure_is_not_substituted_by_eligibility(self):
        # A matched fourth proposal that was not installed cannot exercise authority.
        offers = (None, None, program(3, 0), program(4, 1), program(5, 0))
        cards = packets(offers)
        flat = tuple((((1,) * 4,) * 5) for _ in cards)
        active = g.path(4, offers, flat)
        item = g.fifth(4, offers, flat, flat, active, reviewers(offers), "matched")
        stats = g.authority(item, "matched")
        self.assertEqual(stats["differs"]["matched"], 1)
        self.assertEqual(stats["legal"], 1)
        self.assertEqual(stats["bound"], 0)
        self.assertEqual(stats["exposed"], 0)

    def test_origin_and_previous_identity_after_undo(self):
        stack = Lineage.start(INITIAL)
        stacked = []
        for i in range(3):
            q = s.evidence(84, stack, self.chain[i], self.cards, "active")
            stack, _, _ = stack.consider(self.chain[i], q)
            stacked.append(stack)
        q = s.evidence(84, stack, self.chain[3], self.cards, "active")
        stack, tag, _ = g.option(stack, self.chain[3], q, self.chain[3])
        self.assertEqual((tag, stack.versions), ("restore", stacked[1].versions))
        cards = packets(self.chain)
        q = g.local_question(84, stack, self.chain[-1], cards, cards, "fresh")
        self.assertEqual(q.methods, (2, 5, 1))
        self.assertEqual(q.origin, tuple(cards[k][1] for k in q.methods))
        self.assertEqual(q.audit, tuple(cards[k][4] for k in q.methods))
        with self.assertRaises(ValueError):
            g.option(
                stack,
                self.chain[-1],
                Question(85, q.slot, q.methods, q.origin, q.audit),
                self.chain[3],
            )


if __name__ == "__main__":
    unittest.main()
