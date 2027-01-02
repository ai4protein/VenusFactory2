"""Regression tests for the post hoc analysis of archived assessment forecasts."""
from __future__ import annotations

import hashlib
import importlib
from math import sqrt
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

import numpy as np


HERE = Path(__file__).resolve().parents[2]/"docs/rsi/assessment-changes/corrections"


def offline_modules():
    # Keep these short script names out of the rest of the repository's import path.
    names = ("check", "effects", "forecast_sums", "measures", "intervals")
    with mock.patch.object(sys, "path", [str(HERE), *sys.path]), mock.patch.dict(sys.modules):
        for name in names:
            sys.modules.pop(name, None)
        return tuple(map(importlib.import_module, names))


check, effects, source, m, draws = offline_modules()


def example(b, p, outcome):
    rows = list(zip(b, p, outcome, strict=True))
    x = sum((y-a)**2 for a, _, y in rows)
    z = sum((y-u)**2 for _, u, y in rows)
    d = sum((a-u)**2 for a, u, _ in rows)
    return len(b), x, z, d


class Arithmetic(TestCase):
    def test_midpoint_uses_fractional_thousandths(self):
        start = [10, 756, 340, 121, 900]
        finish = [311, 100, 511, 202, 990]
        target = [0, 1000, 1000, 0, 1000]
        args = example(start, finish, target)
        x, y, gain, s, step, a, half = m.measures(*args, midpoint=True)
        error = (np.array(target)-start)/1000
        move = (np.array(finish)-start)/1000
        before = np.mean(error**2)
        after = np.mean((error-move)**2)
        self.assertAlmostEqual(x, before)
        self.assertAlmostEqual(y, after)
        self.assertAlmostEqual(gain, before-after)
        self.assertAlmostEqual(s, sqrt(before))
        self.assertAlmostEqual(step, np.sqrt(np.mean(move**2)))
        self.assertAlmostEqual(a, np.mean(error*move)/(s*step))
        self.assertAlmostEqual(half, before-np.mean((error-move/2)**2))
        self.assertIsNone(m.measures(*args, midpoint=False)[6])

    def test_magnitude_can_negate_a_positive_alignment(self):
        row = example([400, 100], [800, 750], [1000, 0])
        _, _, change, s, step, a, half = m.measures(*row, midpoint=True)
        self.assertTrue(0 < a < step/(2*s))
        self.assertLess(change, 0)
        self.assertGreater(half, 0)

    def test_zero_movement_is_not_zero_alignment(self):
        flat = m.measures(1, 40000, 40000, 0, midpoint=True)
        moved = m.measures(1, 90000, 40000, 10000, midpoint=True)
        self.assertEqual(flat[4:], (0, None, 0))
        self.assertEqual(m.divide(flat, moved), (0.05, None, None, None))
        vectors = np.array([[40000, 40000, 0], [40000, 90000, 10000]])
        left = draws.factors(vectors, 1_000_000)
        right = draws.factors(vectors[::-1], 1_000_000)
        delta, *parts = draws.contributions(left, right)
        self.assertTrue(np.isfinite(delta).all())
        self.assertTrue(all(np.isnan(v).all() for v in parts))
        self.assertEqual(draws.interval(left[3]), (1, None, None))
        with self.assertRaises(ValueError):
            draws.interval(np.array([np.inf, 0.3]))

    def test_integer_feasibility(self):
        m.validate(1, 100, 980100, 960400)
        for case in ((0, 0, 0, 0), (True, 100, 100, 0), (1, 99, 100, 0),
                     (1, 100, 980101, 0), (1, 500, 500, -1),
                     (1, 250000, 250000, 960402), (1, 200, 200, 1),
                     (1, 90000, 40000, 0), (1, 100, 100, 400)):
            with self.assertRaises(ValueError):
                m.validate(*case)

    def test_six_orders_match_expansion_in_both_directions(self):
        rng = np.random.default_rng(9)
        records = []
        for _ in range(50):
            b, p = rng.integers(10, 991, size=(2, 17)).tolist()
            outcomes = (rng.integers(2, size=17)*1000).tolist()
            records.append(example(b, p, outcomes))
        stats = [m.measures(*row, midpoint=False) for row in records]
        vector = np.asarray([row[1:] for row in records])
        scale = 17_000_000
        left, right = draws.factors(vector, scale), draws.factors(vector[::-1], scale)
        observed = draws.contributions(left, right)
        expected = [m.divide(x, y) for x, y in zip(stats, reversed(stats), strict=True)]
        np.testing.assert_allclose(np.array(observed).T, expected, atol=2e-14, rtol=0)
        np.testing.assert_allclose(draws.contributions(right, left), -np.asarray(observed),
                                   atol=2e-14, rtol=0)

    def test_paired_draws_retain_month_size(self):
        sizes = np.arange(1, 23)
        values = np.arange(264, dtype=np.int64).reshape(12, 22)**2
        for circular in (False, True):
            w, totals = draws.weights(sizes, circular, 17)
            rng = np.random.default_rng(331702 if circular else 331701)
            writers = rng.integers(12, size=(17, 12), dtype=np.int64)
            starts = rng.integers(22, size=(17, 8 if circular else 22), dtype=np.int64)
            for j, (chosen, start) in enumerate(zip(writers, starts, strict=True)):
                months = [(int(i)+h) % 22 for i in start for h in range(3 if circular else 1)][:22]
                actual = sum(int(values[i, k]) for i in chosen for k in months)
                self.assertEqual(actual, w[j] @ values.ravel())
                self.assertEqual(totals[j], 12*sum(sizes[months]))
                self.assertEqual(w[j].sum(), 264)


class DataIntegrity(TestCase):
    def test_expected_pairs_and_history_order(self):
        self.assertEqual((len(m.GROUPS), len(m.CASES), len(m.STEPS)), (15, 180, 9))
        self.assertEqual(m.STEPS[-1], ("swapped.G5", "paired.G5"))
        self.assertNotIn("swapped.G3", m.GROUPS)
        q = dict(C=110, D=345, H=612, M=450, J=120, E=985, F=655, N=760)
        row = {"index": 0, "comparison": {"prefix": 920},
               "programs": {k: {"forecasts": q} for k in m.CASES}}
        blind = [[110, 345, 910, 400] for _ in m.CASES]
        answer = source.distances([row], [blind], [9])
        self.assertEqual(answer[9, m.CASES[-1]], [x*x for x in
                         (235, -565, -55, -800, -330, -492, 640, 330, 225)])
        self.assertEqual(answer[8, m.CASES[0]], [0]*9)
        for bad in (dict(row, index=1), dict(row, programs={}), dict(row, index=False)):
            with self.assertRaises(ValueError):
                source.distances([bad], [blind], [9])
        with self.assertRaises(ValueError):
            source.distances([row], [blind[:-1]], [9])
        with self.assertRaises(ValueError):
            source.distances([row], [blind], [-1])

    def test_invalid_forecast_or_mismatched_average(self):
        q = dict.fromkeys("CDHMJEFN", 400)
        for bad in ([401, 400, 400, 500], [400, 500, 400, 400], [400, 400, 9, 900],
                    [400, 400, 990, 991], [400, 400, True, 200], [400, 400, 410]):
            with self.assertRaises(ValueError):
                source.probabilities(q, bad, 800)
        with self.assertRaises(ValueError):
            source.probabilities(dict(q, H=10.0), [400]*4, 800)
        with self.assertRaises(ValueError):
            source.probabilities(dict(q, prefix=555), [400]*4, 800)

    def test_invalid_chronology_or_partition(self):
        # 280 earlier completions, 140 pending papers and 230 later cases in 22 months.
        calendar = [[i, 3, 500+i] for i in range(420)]
        calendar.extend([420+i, 1000+31*(i % 22), 1900] for i in range(230))
        order = sorted(range(420, 650),
                       key=lambda i: hashlib.sha256(f'["edition33","ordinal",{i}]'.encode()).hexdigest())
        pin = hashlib.sha256((str(order).replace(" ", "")+"\n").encode()).hexdigest()
        partition = {"groups": {"test": pin}}
        months = source.chronology(calendar, partition)
        self.assertEqual(months, [(i-420) % 22 for i in order])
        with self.assertRaises(ValueError):
            source.chronology(calendar, {"groups": {"test": "0"*64}})
        for bad in (calendar[1:], [calendar[0], *calendar[:-1]],
                    [[0, 2000, 1500], *calendar[1:]], calendar[::-1]):
            with self.assertRaises(ValueError):
                source.chronology(bad, partition)

    def test_duplicates_malformed_rows_and_line_endings(self):
        blob = (HERE/"moves.csv").read_bytes()
        lines = blob.splitlines(keepends=True)
        self.assertEqual(effects.move_table(effects.read_moves(blob)), blob)
        malformed = [b"", blob.replace(b"\n", b"\r\n"), blob+lines[1],
                     b"".join([lines[0], lines[2], *lines[2:]]), b"".join(lines[:-1]),
                     blob.replace(lines[1], b"0"+lines[1])]
        for candidate in malformed:
            with self.assertRaises(ValueError):
                effects.read_moves(candidate)
        with self.assertRaises(ValueError):
            effects.indexed([{"month": "1", "history": "a"}]*2)

    def test_release_and_archive_reject_modified_files(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            item = folder/"sources.json"
            item.write_bytes((HERE/"sources.json").read_bytes()+b" ")
            with mock.patch.object(source, "HOME", folder), self.assertRaisesRegex(ValueError, "digest"):
                check.material()
            (folder/"chronology.local").write_bytes(b"[]\n")
            with self.assertRaisesRegex(ValueError, "digest"):
                source.rebuild(folder)
        with self.assertRaises(ValueError):
            source.rebuild(HERE)
        with self.assertRaises(ValueError):
            source.rebuild(Path("relative"))

    def test_incomplete_or_incoherent_intervals(self):
        data = (HERE/"uncertainty.csv").read_bytes()
        lines = data.splitlines(keepends=True)
        self.assertEqual(len(check.intervals(data)), 1548)
        for bad in (b"".join(lines[:-1]), data+lines[1], data.replace(b",gain,0,", b",gain,1,", 1),
                    data.replace(b",gain,0,", b",gain,50001,", 1)):
            with self.assertRaises(ValueError):
                check.intervals(bad)

    def test_standalone_reconstruction_without_site_packages(self):
        result = subprocess.run([sys.executable, "-I", "-B", "-S", "-W", "error", str(HERE/"check.py")],
                                cwd=HERE.parent, text=True, capture_output=True, timeout=45)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Matched 33 earlier intervals", result.stdout)
        self.assertIn("Use --resample", result.stdout)

    def test_missing_numpy_and_wrong_archive_give_actionable_errors(self):
        for args, hint in ((["--resample"], "without -S"), (["--archive", "relative"], "archive path")):
            result = subprocess.run([sys.executable, "-I", "-B", "-S", str(HERE/"check.py"), *args],
                                    cwd=HERE.parent, text=True, capture_output=True, timeout=45)
            self.assertEqual(result.returncode, 2)
            self.assertIn(hint, result.stderr)
            self.assertNotIn("Traceback", result.stderr)
