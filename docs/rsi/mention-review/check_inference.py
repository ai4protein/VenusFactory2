"""Check crossing, direction, margins and the joint family with NumPy."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np

import mention_inference as z
from test_mention_scores import examples
import mention_scores as m


def sample():
    for c, n in (("nlm", 3), ("med", 7)):
        for j in range(n):
            row = examples()
            for k, choices in row["decisions"].items():
                b, a, g = m.ROUTE.decode(k)
                offset = (1+b+j)*(1+g)*(1+(a == "ordinary"))
                choices[-4] = [222+offset, 222+g]
                if a == "withheld":
                    choices[-3] = [1, 260]
            yield c, j, "test", bool(j % 2), *m.grade(row, int(j % 3 == 0))


class Inference(unittest.TestCase):
    def test_literal_cross_on_two_different_article_counts(self):
        sizes = {"nlm": 3, "med": 7}
        _, cubes = z.absorb(sample(), sizes)
        count = 173
        draws, keys = z.resample(cubes, count, chunk=12)
        other, alt = z.resample(cubes, count, chunk=70)
        self.assertEqual(keys, alt)
        rng = np.random.Generator(np.random.PCG64(391701))
        blocks = rng.integers(9, size=(count, 9), dtype=np.int64)
        self.assertEqual(z.digest(blocks.astype("<i8").tobytes()), keys["blocks"])
        for c in ("nlm", "med"):
            n = sizes[c]
            articles = rng.integers(n, size=(count, n), dtype=np.int64)
            self.assertEqual(z.digest(articles.astype("<i8").tobytes()), keys[c])
            self.assertTrue(np.array_equal(other[c], draws[c]))
            self.assertTrue(np.array_equal(cubes[c].sum(axis=(0, 1)), draws[c][0]))
            for i, (b, p) in enumerate(zip(blocks, articles, strict=True)):
                selected = cubes[c][b, :, :][:, p, :]
                self.assertTrue(np.array_equal(selected.sum(axis=(0, 1)), draws[c][1+i]))

    def test_threshold_equalities(self):
        self.assertFalse(z.decision([0.002, 0, 0.1], "superior"))
        self.assertTrue(z.decision([0.002, 0.00001, 0.1], "superior"))
        self.assertFalse(z.decision([0.00199, 0.00001, 0.1], "superior"))
        self.assertFalse(z.decision([0, -0.002, 0], "retain"))
        self.assertFalse(z.decision([0, -0.01, 0.002], "bounded"))
        self.assertFalse(z.decision([0.02, 0, 0.03], "positive"))

    def test_whole_family_and_acceleration(self):
        grouped, cubes = z.absorb(sample(), {"nlm": 3, "med": 7})
        totals, _ = z.resample(cubes, 512)
        family = z.tempo(grouped, totals)
        results = {k: z.analysis(grouped[k], totals[k]) for k in grouped}
        self.assertEqual((len(family["bands"]), len(family["intervals"])), (24, 168))
        self.assertFalse(z.conclusions(results, family)["acceleration"])
        all_vectors = []
        for c in ("med", "nlm"):
            tests = results[c]
            self.assertEqual(len(tests["groups"]["RQ3"]), 33)
            self.assertEqual(len(tests["groups"]["RQ4"]), 14)
            self.assertEqual(tests["intervals"]["C.G5_G1"], [0, 0, 0])
            self.assertEqual(tests["intervals"]["A.G5_G1"], tests["intervals"]["nD.G5_G1"])
            self.assertFalse(any(tests["passed"][k] for k in m.ERRORS))
            for key in z.TARGETS:
                def contrast(arm):
                    first = totals[c][:, z.INDEX["matched", 1, key]]
                    mid = totals[c][:, z.INDEX[arm, 3, key]]
                    end = totals[c][:, z.INDEX[arm, 5, key]]
                    return end/2-mid+first/2

                for a in m.ARMS:
                    vector = contrast("matched")
                    if a != "matched":
                        vector -= contrast(a)
                    vector /= 9*grouped[c]["n"]*1000000
                    name = ".".join((c, key, a, "late_minus_early"))
                    self.assertAlmostEqual(vector[0], family["intervals"][name][0], places=13)
                    all_vectors.append(abs(vector[1:]-vector[0]))
        q = np.quantile(np.max(all_vectors, axis=0), .95, method="linear")
        self.assertAlmostEqual(q, family["half"], places=13)

    def test_reference_margin_and_exposed_flags(self):
        grouped, cubes = z.absorb(sample(), {"nlm": 3, "med": 7})
        totals, _ = z.resample(cubes, 512)
        c = "nlm"
        f = z.analysis(grouped[c], totals[c])
        amount = f["intervals"]["D.vs_basic"]
        self.assertEqual(amount, f["intervals"]["A.G5"])
        independent = []
        for source, _, _, _, fixed, data in sample():
            if source == c:
                for b in range(9):
                    independent.append(data[m.name(b, "matched", 5)]["K"] -
                                       data[m.name(b, "matched", 5)]["D"])
        self.assertAlmostEqual(f["intervals"]["T.G5"][0], np.mean(independent)/1000000)


if __name__ == "__main__":
    unittest.main()
