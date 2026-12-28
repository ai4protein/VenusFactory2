"""Synthetic checks using inert records with no primary scoring methods."""

from collections import namedtuple
from copy import deepcopy
import unittest

from check_screen import check


Case = namedtuple("Case", "features losses")
T = 172_800_000_000  # Raw numerator for one unit of 0.0001.


def fixture():
    # The audit chooses keep on zero ties, install on positive ties,
    # then restore. The respective unique winners are install, restore,
    # keep. All three decisions cost at least one unit versus retaining
    # (or, for a keep, versus the best option).
    keep = Case((0,)*10, (3*T, 0, T))
    install = Case((1, 1) + (0,)*8, (2*T, 3*T, 0))
    restore = Case((-1, 2) + (0,)*8, (0, T, 2*T))
    group = (keep, install, restore) * 6
    # Changing a singleton winner to a tied winning set counts as a change.
    donor = (keep._replace(losses=(3*T, 0, 0)), install, restore) * 6
    waves = [((group,) * 16, (donor,) * 16) for _ in range(4)]
    flow = dict(support=20, sizes=[16] * 8)
    counts = {k: [64] * 3 for k in ("win", "harm", "exercised")}
    criteria = dict.fromkeys(("support", "development", "evaluation", "rotated",
                              "visible", "room"), True)
    criteria.update({f"{k}_{i}": True for k in counts for i in range(3)})
    reports = [["a"*64, "b"*64] for _ in range(4)]
    record = dict(counts=counts, journals=64, cases=1152, variable=64, changed=64,
                  distinct=[0, 0, 0, 1152], losses=[1.666666667, 1.333333333, 1., 2.666666667, 0.],
                  room=1., reports=reports, checks=criteria, advance=True)
    return waves, flow, record


def adjust(waves, position, losses):
    def replace(group):
        return tuple(c._replace(losses=losses) if i % 3 == position else c
                     for i, c in enumerate(group))
    return [(tuple(map(replace, actual)), donor) for actual, donor in waves]


class Verification(unittest.TestCase):
    def test_threshold_ties_and_unique_journals(self):
        waves, flow, record = fixture()
        record["comparison"] = {"unused": True}
        original = deepcopy(record)
        self.assertIsNone(check(waves, flow, record))
        self.assertEqual(original, record)
        # Six repetitions in one journal count only once per action.
        record["counts"]["exercised"][0] *= 6
        with self.assertRaises(ValueError):
            check(waves, flow, record)

    def test_regret_distinct_from_harm(self):
        waves, flow, record = fixture()
        # Install retains positive regret but falls one raw tick short
        # of the harm threshold. Displayed means stay unchanged.
        waves = adjust(waves, 1, (2*T, 3*T-1, 0))
        record["counts"]["exercised"][1] = 0
        record["checks"]["exercised_1"] = False
        record["advance"] = False
        self.assertIsNone(check(waves, flow, record))
        record["counts"]["harm"][1] = 0
        with self.assertRaises(ValueError):
            check(waves, flow, record)

    def test_unrounded_ceiling(self):
        waves, flow, record = fixture()
        waves = adjust(waves, 0, (3*T, 0, T-1))
        record["counts"]["win"][1] = 0
        record["checks"]["win_1"] = False
        record["advance"] = False
        # The printed 1.0 still conceals a shortfall in the exact ceiling.
        with self.assertRaises(ValueError):
            check(waves, flow, record)
        record["checks"]["room"] = False
        self.assertIsNone(check(waves, flow, record))

    def test_all_equal_and_sparse(self):
        _, _, record = fixture()
        tied = Case((0,)*10, (T, T, T))
        sizes = [1, 2, 3, 4, 15, 16, 16, 16]
        waves = [(((tied,)*18,)*n,)*2 for n in sizes[:4]]
        flow = dict(support=19, sizes=sizes)
        record.update(journals=10, cases=180, variable=0, changed=0, losses=[1.]*5, room=0.,
                      counts={k: [0]*3 for k in record["counts"]}, distinct=[0, 180, 0, 0],
                      checks=dict.fromkeys(record["checks"], False), advance=False)
        record["reports"][3][1] = record["reports"][3][0]
        self.assertIsNone(check(waves, flow, record))
        record["checks"]["visible"] = True
        with self.assertRaises(ValueError):
            check(waves, flow, record)

    def test_mismatches(self):
        for field in ("changed", "variable", "cases", "journals", "losses", "distinct",
                      "room", "checks", "advance", "reports", "sizes", "pairing"):
            waves, flow, record = fixture()
            if field in ("losses", "distinct"):
                record[field][2] += 1
            elif field == "advance":
                record[field] = False
            elif field == "reports":
                record[field][0][0] = record[field][0][1]
            elif field == "checks":
                del record[field]["support"]
            elif field == "sizes":
                flow["sizes"][1] -= 1
            elif field == "pairing":
                real, donor = waves[0]
                waves[0] = (real, tuple(tuple(reversed(j)) for j in donor))
            else:
                record[field] += 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                check(waves, flow, record)


if __name__ == "__main__":
    unittest.main()
