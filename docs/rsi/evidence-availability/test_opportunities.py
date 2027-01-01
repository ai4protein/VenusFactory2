"""Keep the gate separate from all later lookups and from the author process."""
from unittest import TestCase

import access_opportunities as o
from availability import order
from test_forecasts import data


class Guarded(dict):
    def __getitem__(self, key):
        if key != "id":
            raise AssertionError("unexpected outcome lookup")
        return super().__getitem__(key)

    def get(self, key, *args):
        raise AssertionError("unexpected field lookup")


def artificial():
    roster, raw = {}, []
    for i, role in enumerate((*o.ROLES, "fit_text", "text", "supplements"), 1):
        ids = [str(i*100+j) for j in range(8)]
        roster[role] = [{"works": [order("entry", k) for k in ids]}]
        for j, identity in enumerate(ids):
            if role in o.ROLES:
                row = dict(id=identity, title="A text about proteins 3", authorString="An entry, A second",
                           firstPublicationDate="2025-01-02", inEPMC="Y", hasSuppl=("N", "Y")[j%2])
            else:
                row = Guarded(id=identity)
            raw.append((None, row))
    return roster, raw


class Boundaries(TestCase):
    def test_disallow_transferred_and_assessment_labels(self):
        roster, raw = artificial()
        study = o.teaching(roster, None, lambda _: iter(reversed(raw)))
        self.assertEqual(set(study), set(o.ROLES))
        self.assertEqual(o.decode(study["fit"][0])[1], (0, 1)*4)
        self.assertNotIn("title", str(study))
        self.assertNotIn("hasSuppl", str(study))
        roster["fit"][0]["works"][0] = roster["text"][0]["works"][0]
        with self.assertRaises(ValueError):
            o.teaching(roster, None, lambda _: iter(raw))

    def test_missing_and_duplicate_cases(self):
        roster, raw = artificial()
        for altered in (raw[1:], raw+raw[:1]):
            with self.assertRaises(ValueError):
                o.teaching(roster, None, lambda _: iter(altered))
        with self.assertRaises(ValueError):
            o.decode([[[0]*9, False]]*8)

    def test_rare_outcomes_stop_before_any_fit(self):
        sample = {role: [[[[0]*9, 1]]*8]*12 for role in o.ROLES}
        values, log = o.evaluate(sample)
        self.assertFalse(values["sufficient"])
        self.assertEqual(len(values["unmet"]), 5)
        self.assertIsNone(log["control"])

    def test_distinct_groups_and_waves(self):
        support = {role: [40, 40] for role in o.ROLES}
        summary = {k: {"journals": dict.fromkeys(o.EVENTS, 2)} for k in o.ROLES[1:]}
        self.assertFalse(o.count_decision(support, summary))
        for value in summary.values():
            value["journals"]["harmful_return"] = 0
        summary["wave1"]["journals"]["harmful_return"] = 30
        self.assertEqual(o.count_decision(support, summary), ["harmful_return:few_waves"])
        summary["wave1"]["journals"]["harmful_return"] = 2
        summary["wave4"]["journals"]["harmful_return"] = 3
        self.assertEqual(o.count_decision(support, summary), ["harmful_return:few_groups"])

    def test_comparison_threshold_is_a_mean(self):
        for n in (1, 4):
            self.assertEqual(o.margins((6000, 6000-1000*n, 6000+1000*n), 2, n),
                             ["beneficial_install", "harmful_return", "wrong_return"])
            self.assertEqual(o.margins((6000, 6000-1000*n, None), 0, n),
                             ["beneficial_install", "false_refusal"])
            self.assertEqual(o.margins((6000, 6001-1000*n, 5999+1000*n), 1, n), [])

    def test_wave_counts_and_paired_decisions(self):
        pool = {}
        for seed, role in enumerate(o.ROLES):
            pool[role] = [[[[*x.values, x.band], y] for x, y in zip(features, truth, strict=True)]
                          for features, truth in data(seed, groups=32)]
        result, trace = o.evaluate(pool)
        for role in o.ROLES[1:]:
            u = result["reviews"][role]
            self.assertEqual(sum(u["decisions"][k] for k in ("kept", "installed", "returned")), 128)
            self.assertEqual(len(trace["diagnostics"][role]), 32)
            for key in (*o.EVENTS, *o.OBSERVED):
                self.assertLessEqual(u["journals"][key], u["decisions"][key])
                self.assertLessEqual(u["journals"][key], 32)
