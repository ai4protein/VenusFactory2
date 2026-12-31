"""Assignment and numerical checks for repeated-input summaries."""
from copy import deepcopy
from itertools import combinations
import unittest

import read_repeats as repeated


def fixture():
    template = dict.fromkeys(repeated.SLOTS, "1")
    rows, requests, responses, reports = {}, [], [], []
    for i in range(12):
        reports.append({})
        for a in repeated.ARMS:
            first = dict(template)
            if a == "paired5":
                first["rank"] = "3"
            if a == "regret":
                first["install"] = "8"
            if (i, a) == (0, "shared"):
                first = None
            rows[i, a] = [first, template]
            reports[-1][a] = dict.fromkeys(("D1", "D2", "J1", "J2", "L1", "L2", "N"), 0)
            if a == "paired5":
                reports[-1][a]["D1"] = 0.25 if i % 2 else -0.25
            if a == "regret" and i % 2:
                reports[-1][a]["D1"] = 0.25
        for left, right in combinations(repeated.ARMS, 2):
            for j in (1, 2):
                old, new = rows[i, left][j - 1], rows[i, right][j - 1]
                labels = None if not old or not new else [k for k in repeated.SLOTS if old[k] != new[k]]
                equal = j == 1 and ((left, right) == repeated.PAIRS[0] or
                                    ((left, right) == repeated.PAIRS[1] and i in (1, 7)))
                a = dict(block=i, left=left, right=right, edit=j, outputs=labels, examples=int(not equal),
                         same_other_fields=True, same_request=equal)
                requests.append(a)
                values = reports[-1]
                scores = {k: values[right][k] - values[left][k] for k in (f"J{j}", f"D{j}", f"L{j}", "N")}
                responses.append(dict(a, right_minus_left=scores))
    return requests, rows, responses, reports


class Numerical(unittest.TestCase):
    def test_counts(self):
        stats = repeated.summarize(repeated.tables(*fixture()))
        self.assertEqual(stats["initial"]["reviewer_change"], 12)
        self.assertEqual(stats["initial"]["identical"], 12)
        self.assertEqual(stats["shared"]["identical"], 2)
        self.assertEqual(stats["shared"]["both_valid"], 11)
        self.assertEqual(stats["shared"]["measures"]["all"]["D1"], dict(signed=0, absolute=0.25))
        self.assertEqual(stats["D1"], dict(larger=6, smaller=0, tied=6))
        self.assertEqual(stats["J1"]["tied"], 12)

    def test_alignment(self):
        data = fixture()
        a, b, c, d = data
        with self.assertRaises(ValueError):
            repeated.tables(a, b, c[::-1], d)
        with self.assertRaises(ValueError):
            repeated.tables(a[:-1], b, c[:-1], d)
        with self.assertRaises(ValueError):
            repeated.tables(a + a[:1], b, c + c[:1], d)
        changed = deepcopy(c)
        changed[0]["right_minus_left"]["N"] = 0.1
        with self.assertRaises(ValueError):
            repeated.tables(a, b, changed, d)
        changed = deepcopy(b)
        changed[1, "paired5"][0]["rank"] = "1"
        with self.assertRaises(ValueError):
            repeated.tables(a, changed, c, d)

    def test_edit_order(self):
        data = repeated.tables(*fixture())
        data[7, 1, "shared", "paired5"]["same_request"] = False
        with self.assertRaises(ValueError):
            repeated.summarize(data)


if __name__ == "__main__":
    unittest.main()
