"""Member clustering, varying sample sizes, and independent checks on artificial tables."""
from copy import deepcopy
from fractions import Fraction
import unittest

import numpy as np

import deposit_statistics as stats
import verify_deposit_statistics as verify
from test_access_score import exercise


def synthetic(size):
    _, tables, _, _ = exercise(2)
    top, *cells = tables["cells"].splitlines(keepends=True)
    data = [top]
    for k in range(size):
        for line in cells[(k % 2)*180:(k % 2+1)*180]:
            fields = line.split(b",")
            fields[0], fields[5] = str(k).encode(), str(int(k % 7 == 4)).encode()
            data.append(b",".join(fields))
    return b"".join(data)


class Paired(unittest.TestCase):
    def test_different_group_sizes(self):
        assignments = [0, 1, 1, 2, 1, 2, 2, 2, 3]
        n = len(assignments)
        random = np.random.default_rng(122)
        mat = random.integers(-80000000, 80000000, (5, 12, n), dtype=np.int64)
        rep = 737
        observed, counts = stats.paired(mat, assignments, 300042, rep)
        rng = np.random.Generator(np.random.PCG64(300042))
        blocks = rng.integers(12, size=(rep, 12), dtype=np.int64)
        members = rng.integers(4, size=(rep, 4), dtype=np.int64)
        for t in (0, 1, 2, 510, 511, 512, 513, 736):
            jj = [j for v in members[t] for j, identity in enumerate(assignments) if identity == v]
            self.assertEqual(12*len(jj), counts[t])
            self.assertTrue(np.array_equal(mat[:, blocks[t]][:, :, jj].sum(axis=(1, 2)), observed[t]))
        self.assertGreater(int(counts.max()), int(counts.min()))
        for col in observed.T:
            values = sorted(Fraction(int(a), int(b)) for a, b in zip(col, counts, strict=True))
            endpoints, _ = stats.limits(col, counts)
            for k, y in zip((1, 39), endpoints, strict=True):
                p = Fraction(k*(rep-1), 40)
                a = int(p)
                exact = (values[a]+(p-a)*(values[a+1]-values[a]))/stats.UNIT
                self.assertEqual(exact, y)
        self.assertRaises(ValueError, stats.paired, mat, list(reversed(assignments)), 3, 5)

    def test_same_point_for_uneven_members(self):
        # One large member and a singleton. Every sampled journal contributes equally.
        data = np.zeros((1, 12, 4), dtype=np.int64)
        data[:, :, 3] = 40
        y, den = stats.paired(data, [0, 0, 0, 1], 300042, 1024)
        self.assertEqual(set(y[:, 0]/den), {0, 10, 40})
        for n in (1, 11, 50):
            data = np.full((1, 12, n), -123, dtype=np.int64)
            values, denom = stats.paired(data, [0]*n, 300042, 53)
            self.assertTrue(np.all(values[:, 0] == -123*denom))
            self.assertEqual(set(denom), {n*12})


class Output(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = [0, 1, 2, 0, 0, 3, 1, 0]
        cls.raw = synthetic(len(cls.groups))

    def test_both_methods(self):
        for members in (self.groups, [0]*8, list(range(8))):
            contact = [k % 3 == 0 for k in range(8)]
            results = stats.calculate(self.raw, members, contact, 550)
            for replay in (False, True):
                actual = verify.confirm(self.raw, members, contact, *results, repeat=replay, count=550)
                self.assertFalse(any(actual.values()))
            if members == list(range(8)):
                self.assertEqual(results[-1]["analysis"]["member"]["sizes"],
                                 results[-1]["analysis"]["journal"]["sizes"])

    def test_corruption(self):
        tag = [True]*8
        m, t, study = stats.calculate(self.raw, self.groups, tag, 630)
        for change in ("digest", "group", "repetitions", "bounds", "sensitivity", "passed"):
            trial = deepcopy(study)
            detail = trial["analysis"]["member"]
            if change == "digest":
                detail["contrasts"]["E_F"]["draws"] = "0"*64
            elif change == "group":
                trial["contrasts"]["D_G1"]["by_member"][0] -= 1
            elif change == "repetitions":
                detail["repetitions"] += 1
            elif change == "bounds":
                detail["contrasts"]["A_G1"]["ranks"][0][0] -= 1
            elif change == "sensitivity":
                trial["contrasts"]["D_G3"]["without_matches"][0][0] += 1
            else:
                detail["families"]["learning"]["met"] += 1
            with self.subTest(fault=change), self.assertRaises(ValueError):
                verify.confirm(self.raw, self.groups, tag, m, t, trial, repeat=True, count=630)

    def test_joint_gate(self):
        primary = {k: True for k in verify.REQUIRED}
        for size in (1, 19, 20, 29):
            study = dict(sizes=[1]*size, analysis={k: dict(families={f: dict(passed=True) for f in primary})
                                                 for k in verify.SEEDS})
            ok = stats.evidence(study, primary)
            self.assertEqual(set(ok["external"].values()), {size >= 20})
            for stage in ("journal", "member", "primary"):
                copy, joint = deepcopy(study), primary.copy()
                if stage == "primary":
                    joint["decisions"] = False
                else:
                    copy["analysis"][stage]["families"]["decisions"]["passed"] = False
                self.assertFalse(stats.evidence(copy, joint)["external"]["decisions"])
