"""Numerical and temporal tests, all on generated observations."""
from dataclasses import replace
from fractions import Fraction
import random
from unittest import TestCase

import access_forecast as f
import verify_forecasts as second


def data(seed=37, groups=12):
    rng = random.Random(seed)
    z = []
    for j in range(groups):
        x = tuple(f.Features(tuple(rng.choice((-1000, 0, 1000)) for _ in range(8)), i % 4)
                  for i in range(8))
        y = tuple(int(rng.random() < (j+1)/(groups+1)) for _ in x)
        z.append((x, y))
    return z


class Models(TestCase):
    def test_projection(self):
        for value in ("Protein example 5", "Test · protein? 59 variants", "Ｆull title: １２"):
            for n in (1, 2, 4, 5, 8, 9, 40):
                row = dict(title=value, authorString=", ".join(["Entry"]*n), firstPublicationDate="2025-03-04")
                sample = f.features(row, str.strip)
                second.attributes(row, str.strip, sample)
                self.assertEqual(sample, f.features(dict(row, hasSuppl="Y", inEPMC="N"), str.strip))

    def test_balanced_and_opposite_journals(self):
        x = (f.Features((0,)*8, 2),)*8
        for y, z, target in [((0,)*8, (1,)*8, Fraction(1, 4)), ((1, 0)*4, (0, 1)*4, Fraction(64))]:
            samples = [(x, y), (x, z)]
            ref = f.fit(samples)
            second.verify_fit(samples, ref)
            self.assertEqual(ref.prior, target)
            self.assertEqual(ref.basic, (0, 0, 0))
            self.assertEqual(ref.mean, Fraction(1, 2))
            self.assertEqual(ref.case(x[0]).grouped, 500)
            self.assertEqual(ref.sequential((0, 1, 1), empirical=False), 600)
            self.assertEqual(ref.sequential((1, 1), empirical=True),
                             round((2+target/2)/(2+target)*1000))

    def test_independent_equations(self):
        for seed in (17, 2, 192):
            panels = data(seed)
            ref = f.fit(panels)
            second.verify_fit(panels, ref)
            with self.assertRaises(ValueError):
                second.verify_fit(panels, replace(ref, basic=(0, 0, 0)))
            for group, (points, levels) in enumerate(panels):
                cases = tuple(map(ref.case, points))
                known = levels[:4]
                pred = f.references(ref, cases, known)
                path = f.path(pred, known, group%4)
                second.verify_series(ref, points, known, cases, pred)
                second.verify_path(known, pred, group%4, path)

    def test_require_both_classes(self):
        x = data()[0][0]
        for bad in [(0,)*8, (1,)*8, (True, False)*4, (0, 1)*3]:
            with self.assertRaises(ValueError):
                f.fit([(x, bad)])
        with self.assertRaises(ValueError):
            f.Features((0,)*7, 1)


class Time(TestCase):
    def test_past_forecasts_use_no_future_flag(self):
        panels = data()
        ref = f.fit(panels)
        cases = tuple(map(ref.case, panels[0][0]))
        for j in range(4):
            a = (0,)*4
            b = (0,)*j+(1,)*(4-j)
            original = f.references(ref, cases, a)
            alternative = f.references(ref, cases, b)
            for x, y in zip(original, alternative, strict=True):
                self.assertEqual(x[:j+1], y[:j+1])
            for k in range(4):
                self.assertEqual(f.path(original, a, k)[:j], f.path(alternative, b, k)[:j])

    def test_no_target_answers_in_terminal_forecasts(self):
        panels = data()
        ref = f.fit(panels)
        cases = tuple(map(ref.case, panels[0][0]))
        known = (1, 0, 0, 1)
        series = f.references(ref, cases, known)
        with self.assertRaises(ValueError):
            f.references(ref, cases, known + (0, 1, 1, 1))
        for k in range(4):
            final = f.path(series, known, k)[-1][1]
            self.assertEqual(len(final.tracks[0].new), 4)
            self.assertEqual(final.observed, known)
        for s in series[-2:]:
            self.assertEqual(len(set(s[4:])), 1)

    def test_common_menu_honors_previous_version(self):
        seq = ((500,)*8, (900,)*8, (100,)*8, (520,)*8, (540,)*8)
        history = f.path(seq, (1, 0, 0, 0), 0)
        self.assertEqual(history[0][2], 1)
        self.assertEqual(history[1][0], (1, 2, 0))
        self.assertEqual(history[1][2], 2)
        self.assertEqual(history[2][0], (0, 3, None))
        second.verify_path((1, 0, 0, 0), seq, 0, history)
