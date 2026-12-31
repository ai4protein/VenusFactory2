"""Only generated numbers. The held panels are never read."""

from dataclasses import replace
import json
import unittest

from shortlists import Document, Marked, Ridge
import wave_summary as w

p = w.p


def article(flag, offset=0):
    # a and b favor opposite ends of both the 80 and the 8 position lists.
    doc = Document(tuple((i * 10 + offset, 1000 - i * 10, *(0,) * 10) for i in range(80)))
    return Marked(doc, flag)


HIGH, LOW = (65535 << 64), 65535
ODD = sum(1 << i for i in range(1, 80, 2))
PART = sum(3 << i for i in range(0, 80, 8))


def samples(x=PART, y=HIGH):
    return tuple(w.Example(article(x, i), article(y, i)) for i in range(15))


def rule(rank="1a", **opts):
    return p.Rule.parse(dict(p.START, rank=rank, **opts))


class Summary(unittest.TestCase):
    def test_displacement_is_joint_and_circular(self):
        wave = tuple(w.Example(article(1 << i, i), article(2 << i, i)) for i in range(15))
        shifted = w.displace(wave)
        for i, row in enumerate(shifted):
            self.assertIs(row.support.document, wave[i].support.document)
            self.assertIs(row.target.document, wave[i].target.document)
            self.assertEqual(row.support.mask, wave[(i + 1) % 15].support.mask)
            self.assertEqual(row.target.mask, wave[(i + 1) % 15].target.mask)
        r = shifted
        for _ in range(14):
            r = w.displace(r)
        self.assertEqual(r, wave)
        for bad in (wave[:-1], [*wave], (*wave[1:], 0)):
            with self.assertRaises(ValueError):
                w.displace(bad)

    def test_after_mistakes(self):
        self.assertEqual(w.outcome_counts(1, (1, 0, None)), (0, 1, 0, 0, 1, 0, 1, 1, 0))
        self.assertEqual(w.outcome_counts(2, (1, 0, 0)), (0, 0, 1, 0, 0, 1, 1, 1, 1))
        self.assertEqual(w.outcome_counts(0, (0, None, 1)), (1, 0, 0, 1, 0, 0, 1, 0, 1))
        self.assertEqual(w.outcome_counts(1, (0, 1, 2)), (0, 1, 0, 0, 0, 0, 1, 1, 1))
        self.assertEqual(w.outcome_counts(2, (2, 1, 2)), (0, 0, 1, 0, 0, 0, 0, 1, 1))

    def test_empty_and_missing(self):
        info = w.report((p.INITIAL, None), (300, None), samples())
        self.assertEqual(info["offers"], [0, None])
        self.assertEqual(info["paths"], [[0]] * 6)
        self.assertEqual(info["examples"], info["transfers"])
        self.assertEqual(info["examples"], [])
        self.assertEqual(info["authority"], [[0] * 9] * 2)
        self.assertTrue(all(x is None for x in w.unavailable().values()))
        self.assertEqual(set(info), set(w.unavailable()))
        self.assertIs(w.carried((p.INITIAL, None, None)), p.INITIAL)
        for bad in [(500,), (500, 2), (None, None)]:
            with self.assertRaises(ValueError):
                w.report((p.INITIAL, None), bad, samples())

    def test_missed_advantage_and_selection(self):
        info = w.report((p.INITIAL, rule(install="1")), (500, 500), samples())
        self.assertEqual(info["offers"], [0, 1000])
        self.assertEqual(info["paths"], [[0], [1000], [1000], [0], [0], [0]])
        self.assertEqual(info["changes"], [0])
        self.assertEqual(info["ranking"][0], [15, 0, 0, 0, 0, 0, 0, 15, 0])
        self.assertEqual(info["ranking"][1], [15, 0, 0, 15, 0, 0, 15, 15, 0])
        self.assertEqual(len(info["examples"]), 6)
        action, change, view = info["examples"][0]
        self.assertEqual((action, change), (0, -2))
        self.assertEqual(view[-5:], (1000, 1000, 1000, 0, 1000))
        self.assertEqual(info["transfers"], [])

    def test_review_is_scored_on_next_actual_menu(self):
        # A promoted review would accept at turn two, while the original refuses.
        menu = (p.INITIAL, rule(install="1"), rule())
        info = w.report(menu, (500, 500, 500), samples())
        self.assertEqual(info["authority"][1], [15, 0, 0, 15, 0, 0, 15, 15, 0])
        self.assertEqual(info["authority"][0], [15, 0, 0, 0, 0, 0, 0, 15, 0])
        self.assertEqual(len(info["transfers"]), 4)
        action, (candidate, prior), delayed, final = info["transfers"][0]
        self.assertEqual((action, prior), (0, None))
        self.assertEqual((delayed, final), ((2, 0, None), (0, 16, None)))
        self.assertEqual(len(candidate), len(p.PROBE))
        self.assertEqual(candidate[:2], (-1000, -1000))

    def test_decisions_ignore_target_labels(self):
        menu = (p.INITIAL, rule(), rule("1c"), rule("1b"), None)
        priors = (300, 400, 500, 300, None)
        left, right = (w.report(menu, priors, samples(ODD, v)) for v in (HIGH, LOW))
        for key in ("ranking", "authority"):
            self.assertEqual(left[key][0], right[key][0])
            self.assertEqual(left[key][1][:3], right[key][1][:3])
        self.assertNotEqual(left["offers"], right["offers"])
        self.assertEqual(left["changes"], right["changes"])
        self.assertEqual(left, w.report(menu, priors, samples(ODD, HIGH)))
        self.assertNotIn("document", json.dumps(left))

    def test_distinct_examples(self):
        items = [(i, 0, i // 2, 0, 0, i) for i in reversed(range(10))]
        self.assertEqual(w.distinct(items, 3), [0, 2, 4])
        self.assertEqual(w.distinct([], 3), [])

    def test_reference(self):
        fitting = (article(HIGH),) * 30
        controls = (Ridge(False, (0,) * 13), Ridge(True, (0,) * 91))
        stats = w.base_summary(fitting, controls)
        self.assertEqual(stats["counts"], [1920, 480])
        self.assertEqual(stats["mean"][1][:2], [715, 285])
        self.assertEqual(stats["single"][0][:2], [1000, 0])
        self.assertEqual(stats["single"][1][:2], [0, 1000])
        self.assertEqual(stats["reference"], [0, 0, 0])
        self.assertEqual(w.base_summary((replace(fitting[0], mask=0),) * 30, controls)["mean"][1], None)
        with self.assertRaises(ValueError):
            w.base_summary(fitting, controls[::-1])
