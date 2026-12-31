"""Synthetic tests for ordering, masking, authority and replay on common menus."""
from dataclasses import replace
from itertools import product
import unittest

import decision_trace as d

p, a = d.p, d.a
FULL = (1, 1) * 5
BETTER = (2, 0) * 5
WORSE = (0, 2) * 5


def page(mask=3, hits=FULL, prior=500):
    return d.Sheet(prior, (mask,) * 10, hits)


def offer(rank="1a", install="1", restore="-1", update="100y", probe="-1", **kw):
    return p.Rule.parse(dict(p.START, rank=rank, install=install, restore=restore,
                             update=update, probe=probe, **kw))


def plans(n=5):
    return ((p.INITIAL, *(offer("1" + k) for k in "abcde"[:n])),
            (page(), *(page(12 if i % 2 == 0 else 48, BETTER if i % 2 == 0 else WORSE) for i in range(n))))


def simulate(menu, sheets, mode="native", rule=None, **kw):
    return d.Episode(tuple(menu), tuple(sheets)).run(mode, rule, details=True, **kw)


class Decisions(unittest.TestCase):
    def test_input_constraints(self):
        for config in [(1001, (3,) * 10, FULL), (True, (3,) * 10, FULL),
                       (0, (3,) * 9, FULL), (0, (4,) * 10, FULL),
                       (0, (7,) * 10, FULL), (0, (3,) * 10, (True,) * 10),
                       (0, (3,) * 10, (3,) * 10)]:
            with self.subTest(config=config), self.assertRaises(ValueError):
                d.Sheet(*config)

    def test_inconsistent_masks_and_unequal_evidence(self):
        for x, y in ((offer(), page(3, BETTER)), (offer(), None), (None, page()),
                     (p.INITIAL, page(12)), (offer(), page(5, (0, 2) * 5, 1000))):
            first = page(hits=(2, 0) * 5) if y and y.picks[0] == 5 else page()
            with self.assertRaises(ValueError):
                simulate([p.INITIAL, x], [first, y])

    def test_action_precedes_delayed(self):
        rule = offer(install="1g 3m")
        menu, sheets = plans(2)
        base = (page(), page(12, (1,) * 10), page(48))
        changed = (base[0], replace(base[1], hits=(1, 2) + FULL[2:]), base[2])
        _, u = simulate(menu, base, "fixed", rule)
        _, v = simulate(menu, changed, "fixed", rule)
        self.assertEqual(u[0].action, v[0].action)
        self.assertEqual(u[0].observation, v[0].observation)
        self.assertNotEqual(u[1].memory, v[1].memory)
        self.assertNotEqual(u[1].action, v[1].action)
        for option in (base, changed):
            _, rows = simulate(menu, option, "masked", rule)
            self.assertEqual([s.memory for s in rows], [d.EMPTY] * 2)
            self.assertEqual([s.observation.history for s in rows], [(), ()])
            self.assertEqual([s.action for s in rows], [0, 0])

    def test_delegation_is_distinct_from_installation(self):
        menu, sheets = plans(3)
        reject = offer(install="-10", restore="-10")
        menu = (p.INITIAL, reject, *menu[2:])
        sheets = (page(), page(192, WORSE), *sheets[2:])
        _, rows = simulate(menu, sheets, "probe", offer(probe="1"))
        self.assertEqual((rows[0].action, rows[0].transfer), (0, 1))
        self.assertEqual(rows[1].ranks[0], 0)
        self.assertEqual(rows[1].reviewers[0], 1)
        self.assertEqual(rows[1].action, 0)
        self.assertEqual(rows[1].memory, (500, 0))

    def test_no_lookahead(self):
        menu, sheets = plans()
        for mode in d.MODES:
            fixed = offer() if mode in ("probe", "fixed", "masked") else None
            acts, trace = simulate(menu, sheets, mode, fixed)
            for n in range(2, len(menu)):
                before, evidence = simulate(menu[:n], sheets[:n], mode, fixed)
                self.assertEqual(before, acts[:n - 1])
                self.assertEqual(evidence, trace[:n - 1])

    def test_missing_drafts_and_duplicate_candidates(self):
        for present in product((0, 1), repeat=5):
            menu = (p.INITIAL, *(p.INITIAL if v else None for v in present))
            sheets = tuple(page() if item else None for item in menu)
            for mode in ("latest", "native", "greedy", "cumulative", "static"):
                choices, _ = simulate(menu, sheets, mode)
                self.assertEqual([x[0] for x in choices], list(present) if mode == "latest" else [0] * 5)
                self.assertTrue(all(x[1] == 0 for x in choices))

    def test_veto_preserves_option_features(self):
        menu = (p.INITIAL, offer(install="-1", restore="3"), offer("1b"), None)
        sheets = (page(), page(12, BETTER), page(48, WORSE), None)
        _, plain = simulate(menu, sheets)
        _, veto = simulate(menu, sheets, "no_rank_return")
        self.assertEqual(plain[1].observation, veto[1].observation)
        self.assertEqual(plain[1].ranks[2], 0)
        self.assertEqual(plain[1].action, 2)
        self.assertNotEqual(veto[1].action, 2)
        self.assertIsNotNone(veto[1].install_score[2])
        self.assertTrue(all(s.votes[0] == s.action for s in veto))

    def test_two_independent_undo_stacks(self):
        menu, pages = plans()
        menu = (p.INITIAL, offer(probe="5r", restore="4"), *menu[2:])
        actions, rows = simulate(menu, pages, "probe", offer(probe="3r 1"))
        self.assertEqual([s.reviewers[0] for s in rows], [0, 1, 0, 3, 0])
        self.assertEqual([s.transfer for s in rows], [1, 2, 1, 2, 1])
        self.assertEqual((rows[1].ranks[0], rows[1].action), (1, 2))
        self.assertEqual(rows[2].ranks[0], 0)
        self.assertEqual(len(actions), 5)

    def test_original_and_restricted_controls_share_prefix(self):
        menu, sheets = plans()
        ep = d.Episode(menu, sheets)
        variants = [(m, offer() if m in ("probe", "fixed", "masked") else None) for m in d.MODES]
        for mode, program in variants + list(reversed(variants)):
            out = ep.run(mode, program, details=True)
            self.assertEqual(out, simulate(menu, sheets, mode, program))
            self.assertEqual(ep.run(mode, program)[0], out[0])
            if mode == "no_review_return":
                self.assertTrue(all(x != 2 for _, x in out[0]))
            if mode == "coupled":
                self.assertTrue(all(x == y for x, y in out[0]))
            if mode == "frozen":
                self.assertEqual(ep.run("fixed", p.INITIAL)[0], out[0])

    def test_fixed_zero_is_stable(self):
        rule = offer(install="0", restore="0", probe="0")
        menu, sheets = plans()
        acts, rows = simulate(menu, sheets, "fixed", rule)
        self.assertEqual(acts, ((0, 0),) * 5)
        self.assertEqual(rows[-1].observation.history, ((1, 0, None),) * 4)
        self.assertEqual(len(rows[-1].trace()), 14)

    def test_bad_modes_and_menus(self):
        menu, sheets = plans()
        ep = d.Episode(menu, sheets)
        for mode, rule in (("typo", None), ("native", offer()), ("probe", None),
                           ("masked", None), ("fixed", {}), ("coupled", 1)):
            with self.assertRaises(ValueError):
                ep.run(mode, rule)
        with self.assertRaises(ValueError):
            d.Episode(menu[1:], sheets[1:])
        with self.assertRaises(ValueError):
            d.Episode(menu, sheets[:-1])


if __name__ == "__main__":
    unittest.main()
