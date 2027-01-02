"""Fictitious calendars and fixed predictors. No private archives are read."""
from datetime import date, timedelta
from random import Random
from unittest import TestCase, mock

import baselines as ref
import calendar_roles as periods
import schema
from source import SUBJECTS
from test_identity import example


def artificial(seed=19):
    rng = Random(seed)
    raw = example()
    reshaped = {k: schema.Initial(v.field, v.day, rng.randrange(5, 26), rng.randrange(65, 320),
                                  rng.randrange(2)) for k, v in raw.items()}
    roles, report = schema.allocate(reshaped)
    assert report["sufficient"]
    roster = dict(metadata={k: v.export() for k, v in reshaped.items()}, roles=roles)
    papers = {}
    for i, (key, item) in enumerate(reshaped.items()):
        parts = {1: (item.field, item.day, None)}
        if rng.randrange(10) < 3+item.topic:
            parts[2] = item.field, item.day+timedelta(days=rng.randrange(1, 181)), None
        papers[key] = parts
    return roster, papers


class Collection(TestCase):
    def test_day_180_eligible_day_181_and_different_feed_excluded(self):
        start = date(2020, 1, 1)
        record = [[1, SUBJECTS[0], start.isoformat()]]
        def other(days, f=0):
            return [2, SUBJECTS[f], (start+timedelta(days=days)).isoformat()]
        self.assertEqual(periods.flag(record), 0)
        for days, f, accepted in [(0, 0, 1), (1, 0, 1), (180, 0, 1), (181, 0, 0), (3, 1, 0)]:
            self.assertEqual(periods.flag([*record, other(days, f)]), accepted)
        with self.assertRaises(ValueError):
            periods.flag([*record, other(-1)])
        with self.assertRaises(ValueError):
            periods.flag([*record, other(2), other(3)])

    def test_targets_cannot_change_training_or_support(self):
        roster, papers = artificial()
        with mock.patch.object(periods, "flag", side_effect=AssertionError):
            a = periods.partition(roster, papers)
            for key in periods.sections(roster)["targets"]:
                base, day, _ = papers[key][1]
                if 2 in papers[key]:
                    del papers[key][2]
                else:
                    papers[key][2] = base, day+timedelta(days=150), None
            b = periods.partition(roster, papers)
        for section in ("support.local", "teaching.local"):
            self.assertEqual(a[section], b[section])
        self.assertNotEqual(a["targets.local"], b["targets.local"])
        support = a["support.local"]
        self.assertTrue(set(support["dates"]).isdisjoint(a["targets.local"]))

    def test_roles_cannot_overlap(self):
        roster, papers = artificial()
        group = roster["roles"]["fields"][SUBJECTS[0]][0][0]
        group[0] = roster["roles"]["fit"][0]
        with self.assertRaises(ValueError):
            periods.partition(roster, papers)


class Predictors(TestCase):
    def test_covariates_rounded_then_multiplied(self):
        early = schema.Initial(SUBJECTS[1], date(2023, 1, 1), 12, 105, 1)
        self.assertEqual(ref.features(early).values, (1000, -400, -200, 160, 40, -400, -200, 80))
        late = schema.Initial(SUBJECTS[0], date(2024, 12, 31), 100, 490, 0)
        self.assertEqual(ref.features(late).values, (0, 1000, 1000, 1000, 1000, 0, 0, 1000))

    def test_failed_event_count_stops_before_fitting(self):
        info = periods.partition(*artificial())["teaching.local"]
        info["dates"] = {k: v[:1] for k, v in info["dates"].items()}
        with mock.patch.object(ref, "fit_model", side_effect=AssertionError):
            summary, study = ref.teaching(info)
        self.assertIsNone(study)
        self.assertFalse(summary["admitted"])
        self.assertEqual(len(summary["failures"]), 5)

    def test_fit_choices_and_opportunities(self):
        inputs = periods.partition(*artificial())["teaching.local"]
        summary, run = ref.teaching(inputs)
        self.assertTrue(summary["admitted"], summary["failures"])
        fitting, waves, model = run
        self.assertEqual(len(fitting), 80)
        self.assertEqual(len(waves), 4)
        for counts in summary["counts"]:
            self.assertEqual(counts["install_offered"], 60)
            self.assertLessEqual(counts["return_mistake"], counts["return_chosen"])
        reference = waves[0][0][0]
        self.assertEqual(len(reference.known), 4)
        self.assertEqual(len(model.basic), 3)
        self.assertEqual(len(model.rich), 9)

    def test_case_label_not_allowed_in_support(self):
        with self.assertRaises(ValueError):
            ref.episode(0, 2, [3, 4, 5, 6], {}, {2: 0}, None)
