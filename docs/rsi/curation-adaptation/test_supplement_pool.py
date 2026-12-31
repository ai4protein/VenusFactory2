"""Supplementation never changes the direction or role of an existing paper pair."""
from collections import Counter
from fractions import Fraction
import unittest

import additional_links as d
import pairing as p
import supplement_pool as s


def item(n, venue, kind="training", name=d.NAME):
    return dict(index=n, numbers=[str(n+1)], origin=kind, group=name, venues=venue, people=[])


def pick(rows):
    return {p.identity(x): list(range(80)) for x in rows}


def fixed():
    rows = [item(n, ["first"], name="ProGene") for n in range(2)]
    samples = pick(rows)
    result, _ = p.classify(rows, samples)
    return rows, dict(samples=samples, pairs=result)


class SupplementalAssignment(unittest.TestCase):
    def test_prospective_fraction(self):
        self.assertEqual(s.select("fit", Counter(), Counter(), 4), Fraction(1, 2))
        self.assertEqual(s.select("fit", Counter(fit=6), Counter(fit=11), 3), Fraction(1, 12))

    def test_restricted(self):
        counts = {str(n): 1 for n in range(23)}
        fixed_keys = {"0", "12"}
        assigned = s.assign(counts, fixed_keys, [])
        self.assertEqual(set(assigned.values()) & {"other"}, set())
        self.assertTrue(all(assigned[k] == "same" for k in fixed_keys))
        self.assertEqual(s.assign(dict(reversed(list(counts.items()))), fixed_keys, []), assigned)

    def test_budgets(self):
        roles = s.assign({n: 2 for n in range(54)}, set(), [])
        self.assertEqual(Counter(roles.values()), Counter(fit=6, wave1=6, wave2=6, wave3=6, wave4=6, same=24))

    def test_bad_count_or_venue(self):
        self.assertRaises(ValueError, s.assign, {"x": 0}, set(), [])
        self.assertRaises(ValueError, s.assign, {"x": 9}, set(), [])
        self.assertRaises(ValueError, s.assign, {}, {"x"}, [])
        self.assertRaises(ValueError, s.assign, {"x": 2}, set(), [dict(role="fit", venue="x")])

    def test_development_stays_held_if_short(self):
        group = [item(0, ["a"], "development"), item(1, ["a"]), item(2, ["a"])]
        samples = pick(group)
        samples[p.identity(group[0])] = []
        sets, hold, counts = s.form(group, samples, set(), p.components(group))
        self.assertEqual(set(sets), hold)
        self.assertEqual(counts["development"]["short"], 1)
        self.assertEqual(counts["training"]["paired"], 2)
        self.assertEqual(set(s.assign({v: len(xs) for v, xs in sets.items()}, hold, []).values()), {"same"})

    def test_do_not_pair_across_subsets(self):
        rows = [item(0, ["a"], "development"), item(1, ["a"])]
        sets, hold, counts = s.form(rows, pick(rows), set(), p.components(rows))
        self.assertFalse(sets or hold)
        self.assertTrue(all(q["unpaired"] == 1 for q in counts.values()))

    def test_cap_priority(self):
        group = [item(n, ["a"], "development" if n < 14 else "training") for n in range(24)]
        sets, hold, counts = s.form(group, pick(group), set(), p.components(group))
        self.assertEqual(counts["development"]["paired"], 14)
        self.assertEqual(counts["training"]["paired"], 2)
        self.assertEqual(counts["training"]["cap"], 8)
        self.assertEqual(len(hold), 1)
        self.assertEqual(len(next(iter(sets.values()))), 8)

    def test_preservation(self):
        old, saved = fixed()
        current = [item(k, ["new"]) for k in range(3, 5)]
        status, revised = s.paired(old, saved, current, pick(current))
        self.assertFalse(status["eligible"])
        self.assertEqual(revised["pairs"][:1], saved["pairs"])
        self.assertEqual(status["actual"], 2)

    def test_exclude_every_prior_journal(self):
        old, saved = fixed()
        current = [item(k, ["first"]) for k in range(3, 5)]
        status, revised = s.paired(old, saved, current, pick(current))
        self.assertEqual(status["counts"]["training"]["overlapping"], 2)
        self.assertEqual(revised["pairs"], saved["pairs"])
        self.assertFalse(status["eligible"])

    def test_bridge_is_fatal(self):
        rows, _ = fixed()
        rows += [item(n, ["b"], name="Genia") for n in (2, 3)]
        samples = pick(rows)
        prev = dict(samples=samples, pairs=p.classify(rows, samples)[0])
        current = [item(5, ["b", "first"])]
        status, revised = s.paired(rows, prev, current, pick(current))
        self.assertFalse(status["eligible"])
        self.assertEqual(status["conflicts"], 1)
        self.assertIsNone(revised)


if __name__ == "__main__":
    unittest.main()
