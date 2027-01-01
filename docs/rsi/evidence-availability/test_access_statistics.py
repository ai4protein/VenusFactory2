from copy import deepcopy
from fractions import Fraction
from unittest import TestCase

import numpy as np

import access_statistics as primary
import verify_access_statistics as peer
from access_actions import report
from test_access_score import exercise


class Sampling(TestCase):
    def test_fixed_draw_order(self):
        for n in (2, 7, 82, 133):
            x = np.random.default_rng(7).integers(-400_000_000, 400_000_000, (4, 12, n), dtype=np.int64)
            repetitions = 1031
            y = primary.resample(x, 290041, repetitions)
            direct = peer.bootstrap(dict(enumerate(x.tolist())), n, 290041, repetitions)
            rng = np.random.Generator(np.random.PCG64(290041))
            rows = rng.integers(0, 12, (repetitions, 12), dtype=np.int64)
            cols = rng.integers(0, n, (repetitions, n), dtype=np.int64)
            for k in range(len(x)):
                self.assertTrue(np.array_equal(y[:, k], direct[k]))
                for i in (0, 511, 512, 513, repetitions-1):
                    expected = sum(int(x[k, a, b]) for a in rows[i] for b in cols[i])
                    self.assertEqual(y[i, k], expected)

    def test_quantile_and_decision_boundaries(self):
        for values in ([0, 1, 7, 15], [-92, -10, 50], [-30, -30, 8, 1000], list(range(50_000))):
            for item in (1, 39):
                actual = Fraction(primary.percentile40(values, item), 40)
                self.assertEqual(actual, peer.interpolated(values, item))
        self.assertTrue(primary.meets("gain", 2, 1, 1000))
        self.assertFalse(primary.meets("gain", 2, 0, 1000))
        self.assertFalse(primary.meets("gain", 2, 1, 1001))
        self.assertFalse(primary.meets("noninferior", -1, -80, 1000))
        self.assertTrue(primary.meets("noninferior", -1, -79, 1000))

    def test_offset_makes_adaptation_look_better(self):
        cube = {k: np.zeros((3, 5, 12, 1), dtype=np.int64) for k in primary.METRICS}
        cube["C"][0, 4] = 800_000
        cube["A"] = cube["C"]-cube["D"]
        keys, data = primary.differences(cube)
        mapped = {k[1:3]: row for k, row in zip(keys, data, strict=True)}
        self.assertTrue((mapped["A", "G1"] == 8_000_000).all())
        self.assertTrue((mapped["D", "G1"] == 0).all())
        self.assertTrue((mapped["C", "G1"] == -8_000_000).all())
        _, study = primary.calculate("text", cube, np.zeros((1, 2), bool), n=150)
        self.assertFalse(study["families"]["learning"]["passed"])


class Publication(TestCase):
    @classmethod
    def setUpClass(cls):
        _, data, _, _ = exercise(2)
        cls.table = data["cells"]

    def test_end_to_end(self):
        for source in primary.SEEDS:
            cubes, mask = primary.load(self.table, 2)
            computed, details = primary.calculate(source, cubes, mask, n=671)
            readback = list(peer.rows(report(primary.FIELDS, computed)))
            means = report(("task", "arm", "generation", *primary.METRICS), primary.means(source, cubes))
            mats, overlap = peer.extract(self.table, 2, list(peer.rows(means)))
            self.assertEqual(len(readback), len(mats))
            self.assertEqual(len(mats), 37)
            for repeat in (False, True):
                self.assertEqual(peer.confirm(details, readback, mats, overlap, repeat=repeat), details["families"])
            self.assertEqual(sum(f["required"] for f in details["families"].values()), 37)
            broken = deepcopy(details)
            broken["contrasts"]["E_B"]["draws"] = "f"*64
            with self.assertRaises(ValueError):
                peer.confirm(broken, readback, mats, overlap, repeat=True)

    def test_missing_journals_and_edits(self):
        cube, flags = primary.load(self.table, 2)
        flags[:, 0] = True
        computed, _ = primary.calculate("supplements", cube, flags, n=120)
        for line in peer.rows(report(primary.FIELDS, computed)):
            self.assertEqual((line["own_free_n"], line["both_free_n"]), ("0", "0"))
            self.assertEqual((line["own_free"], line["both_free"]), ("", ""))
        with self.assertRaises(ValueError):
            primary.load(self.table, 3)
        with self.assertRaises(ValueError):
            primary.load(self.table+self.table.splitlines(keepends=True)[1], 2)
