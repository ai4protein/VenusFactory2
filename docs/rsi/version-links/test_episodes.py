"""Synthetic tests of blinded probability construction and fixed offer allocation."""
from dataclasses import replace
from fractions import Fraction as Q
from hashlib import sha256
from heapq import heappop, heappush
import json
from math import fsum
import unittest
from unittest.mock import patch

import competence
import episodes
import exposure


def row(year, i, journal, correct=False, blank=False):
    return dict(q=f"private-query-{year}-{i}", journal=f"private-journal-{journal:03}",
                year=year, literal=False, available=True, correct=correct,
                nonempty=not blank, features=None if blank else [0.0]*10)


def prior(balanced=False):
    # With all labels false, the rate wins the tie with the exact indicator.
    return [row(year, i, i, balanced and i % 2 == 0)
            for year in (2019, 2020) for i in range(4)]


def sample(sizes):
    return [row(2021, f"{j}-{i}", j, i < j % size) for j, size in enumerate(sizes)
            for i in range(size)]


class Transfer(unittest.TestCase):
    def test_zero_support_and_precedence(self):
        for sizes in ([], [21]*19+[0], [20]*19+[19], [30]*19):
            output, info = episodes.build(prior()+sample(sizes), "rate")
            self.assertEqual(output, ())
            self.assertFalse(info["sufficient"])
            self.assertEqual(info["episodes"], 0)
            self.assertEqual(info["batch_sizes"], [])
            self.assertIsNone(info["allocation"])
        with self.assertRaisesRegex(ValueError, "reference selection"):
            episodes.build(prior()+sample([20]*20), "exact")
        with self.assertRaisesRegex(ValueError, "repeated query"):
            episodes.build(prior()+prior()[:1], "rate")

    def test_all_duplicate_rules_zero_offers_and_empty_lists(self):
        test = sample([20]*20)
        test[0].update(nonempty=False, features=None, correct=False)
        data, info = episodes.build(prior(True)+test, "rate")
        self.assertEqual(len(data), 1)
        self.assertEqual(info["episodes"], 1)
        self.assertEqual(info["earlier_journals"], 4)
        self.assertEqual(info["earlier_queries"], 80)
        self.assertEqual(info["batch_sizes"], [20]*20)
        self.assertEqual(info["batch_journals"], [1]*20)
        self.assertEqual(len(info["duplicate_probabilities"]), 10)
        self.assertEqual(len(info["duplicate_gains"]), 6)
        self.assertEqual(info["zero_query_gains"], [400]*4)
        self.assertEqual(info["zero_batch_gains"], [20]*4)
        self.assertEqual(info["zero_offers"], [5]*4)
        self.assertEqual(data, ((((Q(),)*4,)*4,)*5,))
        self.assertNotIn("private-", json.dumps(info, allow_nan=False))
        for wave in data[0]:
            factual, _, _ = exposure.wave({"entry": 0, "keep": 0}, (), wave)
            self.assertTrue(all(x.action == "R" and x.gain == 0 for x in factual))

    def test_journal_assignment_by_heap_and_order_by_sha(self):
        sizes = [12+(11*j) % 15 for j in range(57)]
        test = sample(sizes)
        data, info = episodes.build(prior()+test, "rate")
        self.assertEqual(len(data), 2)
        bins = [[] for _ in range(40)]
        heap = [(0, i) for i in range(40)]
        for j in sorted(range(len(sizes)), key=lambda k: (-sizes[k], k)):
            load, index = heappop(heap)
            bins[index].append(j)
            heappush(heap, (load+sizes[j], index))
        order = sorted(range(40), key=lambda i:
                       sha256(b"version-episode-v1/"+str(i).encode("ascii")).digest())
        groups = [bins[i] for i in order]
        self.assertEqual(info["batch_sizes"], [sum(sizes[j] for j in b) for b in groups])
        self.assertEqual(info["batch_journals"], list(map(len, groups)))
        self.assertEqual(info["earlier_queries"], sum(sizes[:4]))
        self.assertEqual(episodes.build(prior()+test[::-1], "rate"), (data, info))

        # Every query has the same features. Only correct counts vary by journal.
        reference = prior()
        one = competence.predict(competence.fit(reference[4:]), test[0])["ridge"]
        both = competence.predict(competence.fit(reference), test[0])["ridge"]
        estimates = (one, both, 0.0, fsum((one, both, 0.0))/3)
        for i, group in enumerate(groups):
            size = sum(sizes[j] for j in group)
            hits = sum(j % sizes[j] for j in group)
            e, pos = divmod(i, 20)
            wave, stage = divmod(pos, 4)
            for a, p in enumerate(estimates):
                total = hits*(10**12-round((1-p)**2*10**12))
                total -= (size-hits)*round(p**2*10**12)
                got = data[e][wave][a][stage]
                self.assertIs(type(got), Q)
                self.assertEqual(got, Q(total, size*10**8))

    def test_episode_cap_and_unbalanced_outlier(self):
        sizes = [500]+[20]*162
        data, info = episodes.build(prior()+sample(sizes), "rate")
        self.assertEqual(len(data), 8)
        self.assertEqual(max(info["batch_sizes"]), 500)
        self.assertEqual(sum(info["batch_sizes"]), sum(sizes))
        self.assertEqual(sum(info["batch_journals"]), len(sizes))
        self.assertEqual(set(info["gradient_inf"]), {"2019", "2020", "2019+2020"})
        self.assertLessEqual(max(info["gradient_inf"].values()), competence.GRADIENT_TOL)

    def test_freeze_before_scoring_and_no_label_or_key_in_predict(self):
        test = sample([20]*20)
        count = 0
        predict = competence.predict

        def checked(state, obs):
            nonlocal count
            self.assertEqual(set(obs), {"features", "nonempty"})
            count += 1
            return predict(state, obs)

        class Guard(dict):
            def __getitem__(self, key):
                if key == "correct" and count < 4+3*len(test):
                    raise AssertionError("early outcome access")
                return super().__getitem__(key)

        with patch.object(competence, "predict", checked):
            actual, base = episodes.build(prior()+list(map(Guard, test)), "rate")
        opposite = [dict(x, correct=not x["correct"]) for x in test]
        other, flipped = episodes.build(prior()+opposite, "rate")
        self.assertEqual(base["allocation"], flipped["allocation"])
        self.assertEqual(base["predictions"], flipped["predictions"])
        self.assertNotEqual(actual, other)

    def test_separate_rounding_and_gradient_failure(self):
        self.assertEqual(episodes._gains((1.25e-6, .5e-6), False), (2,))
        fit = competence.fit

        def bad_recent_fit(rows):
            state = fit(rows)
            if all(x["year"] == 2020 for x in rows):
                return replace(state, gradient_inf=2*competence.GRADIENT_TOL)
            return state

        with patch.object(competence, "fit", bad_recent_fit):
            with self.assertRaisesRegex(ValueError, "gradient"):
                episodes.build(prior()+sample([20]*20), "rate")


if __name__ == "__main__":
    unittest.main()
