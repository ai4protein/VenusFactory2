"""All votes, words, labels and assignments here are synthetic."""
from copy import deepcopy
from itertools import product
import json
import unittest

from archive_client import pack
import joint_signal as signals
import replay_information as r
import score_edits as primary
import score_information as scorer
from test_assessment_inputs import dummy, studies
from test_score_edits import setup

public = scorer.public
p = r.trace.p


def schedules(install, update, history=(1, 1, 1, 1, 1)):
    rule = p.Rule.parse(dict(p.START, install=install, update=update, restore="0"))
    menus = [(0, 1, None)] * 5
    outputs = tuple(v for h in history for v in (0, h))
    first = [r.trace.Sheet(500, (3,) * 10, (0,) * 10), r.trace.Sheet(500, (12,) * 10, outputs)]
    second = [(sheet.prior, sheet.picks, sheet.hits) for sheet in first]
    data = [r.alt.views(t, choice, second, False) for t, choice in enumerate(menus, 1)]
    votes = r.primary(rule, r.views(menus, first))
    if votes != r.secondary(rule.export(), data):
        raise ValueError("unequal paths")
    return dict(zip(r.SETTINGS, votes, strict=True))


class Interventions(unittest.TestCase):
    def test_previous_checks_and_no_outcome_information(self):
        for term, changed in (("1q", "CMPUJ"), ("1x", "PJ"), ("1m", "UJ")):
            seen = schedules(term, "100y")
            for label, sequence in seen.items():
                self.assertEqual(sequence, [0] + [int(label in changed)] * 4)
        for label, path in schedules("1m", "100a").items():
            self.assertEqual(path, [0] + [int(label in "MPUJ")] * 4)

    def test_no_current_or_future_value(self):
        for formula in ("1x", "1m", "2q 2x 3m"):
            reference = schedules(formula, "100y", (0,) * 5)
            for turn in range(5):
                history = [0] * 5
                history[turn] = 1
                other = schedules(formula, "100y", history)
                for mode in r.SETTINGS:
                    self.assertEqual(reference[mode][:turn + 1], other[mode][:turn + 1])
                    if mode in "ZCM":
                        self.assertEqual(reference[mode], other[mode])

    def test_no_score_differences(self):
        for install, update in (("1m", "100y"), ("1x", "-30m 60e"), ("1g 2m", "100a")):
            v = schedules(install, update, (0,) * 5)
            self.assertTrue(all(v[k] == v["M"] for k in "PUJ"))
        self.assertEqual(r.tied((2, None, 0)), (2, None, 2))

    def test_tampered_anchor_or_illegal_action(self):
        paths = [[0] * 5 for _ in r.SETTINGS]
        menus = [(0, 1, None)] * 5
        baseline = [[0] * 5] * 2
        r.check(paths, menus, baseline)
        for a, t, v in ((0, 1, 1), (5, 4, 1), (3, 0, 1), (4, 3, 2)):
            copied = deepcopy(paths)
            copied[a][t] = v
            with self.assertRaises(ValueError):
                r.check(copied, menus, baseline)

    def test_transition_counts(self):
        for scores in product(range(3), repeat=3):
            for a, b in product(range(3), repeat=2):
                moves = (a, a, a, b, a, b)
                row = scorer.grade_turn(scores, moves, False)
                self.assertEqual(row, scorer.grade_turn(scores, moves, True))
                public.validate_turn(dict.fromkeys(public.FREQUENCIES, 0) | row, 1, 4)
                if a != b:
                    with self.assertRaises(ValueError):
                        public.validate_turn(dict.fromkeys(public.FREQUENCIES, 0) | row, 1, 1)

    def test_interaction_counted_once(self):
        row = dict(zip(public.VALUES, public.portions([7, 8, 10, 15, 19, 27], 100), strict=True))
        self.assertAlmostEqual(row["history"], 0.20)
        self.assertAlmostEqual(row["interaction"], 0.03)
        self.assertAlmostEqual(row["earlier"], 0.065)
        self.assertAlmostEqual(row["update"], 0.105)
        self.assertAlmostEqual(row["count"] + row["state"] + row["earlier"] + row["update"], row["history"])


class PublicTables(unittest.TestCase):
    def test_end_to_end(self):
        actors, specification = setup()
        examples, _ = dummy(3)
        runner = r.trial.Replays(*actors)
        subset = {i: json.loads(pack(runner.run(*case))) for i, case in examples.items()}
        observed = {k: x for k, (x, _) in examples.items()}
        written = r.batch(actors, iter(subset.items()), observed, False, 2)
        self.assertEqual(r.batch(actors, iter(subset.items()), observed, True, 2), written)
        with self.assertRaises(ValueError):
            r.describe(written[:-1], 3, "mock", {})
        bad = bytearray(written)
        bad[0] = (bad[0] + 1) % 2
        with self.assertRaises(ValueError):
            r.describe(bad, 3, "mock", {})
        _, masks = dummy()
        groups = studies()
        frames = r.source.frames(groups)
        records = [(k, subset[783 + (k - 783) % 3]) for k in masks]
        votes = written * 32
        frozen = r.describe(votes, 96, "mock", {})
        limits, roles = {}, {}
        for endpoint, (ids, panel) in frames.items():
            values = [r.trial.extremes(subset[783 + (i - 783) % 3]) for i in ids]
            limits[endpoint] = dict(limits=r.trial.bounds(panel, values))
            roles[endpoint] = dict(pairs=len(ids), journals=len(panel.parts()),
                                   retained=panel.omit.count(False), retained_journals=len(panel.parts(True)))
        data, _ = primary.summaries(frames, masks, iter(records), specification, limits)
        detail = json.loads(data["changes.json"])
        grades = signals.summarize(groups, masks, iter(records))
        tables = scorer.tables(frames, masks, iter(records), votes)
        self.assertEqual(tables, scorer.tables(frames, masks, iter(records), votes, independent=True))
        checked = public.inspect_tables(tables, frozen, roles, detail, grades)
        self.assertEqual(len(checked), 1040)
        self.assertEqual(len(tables[public.COUNTS].splitlines()), 361)
        for name in tables:
            with self.assertRaises(ValueError):
                public.inspect_tables(dict(tables, **{name: tables[name] + b"\n"}), frozen, roles, detail, grades)
        line = checked["keyword", "all", "shared", 1, "mean"]
        line["update"] += 0.0001
        with self.assertRaises(ValueError):
            public.inspect_effects(public.effects(checked), roles, detail)
        with self.assertRaises(ValueError):
            public.inspect_tables(tables, dict(frozen, different_from_M=[-1] * 6), roles, detail, grades)


if __name__ == "__main__":
    unittest.main()
