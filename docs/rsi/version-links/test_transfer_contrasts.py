"""In-memory synthetic scores. No article rows, private receipts or model calls."""

from fractions import Fraction as Q
import json
from random import Random
import unittest

if __package__:
    from .transfer_contrasts import compare
else:
    from transfer_contrasts import compare


def fixture(n=3):
    scores = []
    for _ in range(n):
        row = {key: Q() for key in ("fixed", "joint", "last", "refuse", "withdraw", "accept")}
        for p in range(3):
            for branch, trajectory in (("carry", (0, 2, 4)), ("reset", (0, 1, 2)),
                                       ("reassign", (0, -1, 0))):
                for rev, score in zip((1, 3, 5), trajectory):
                    row[f"{p}-{branch}-r{rev}-matched"] = Q(score)
                    row[f"{p}-{branch}-r{rev}-rotated"] = Q(score-1)
        scores.append(row)
    return scores


class TransferTest(unittest.TestCase):
    def test_all_thirteen_and_matched_increments(self):
        result = json.loads(json.dumps(compare(fixture())))
        self.assertTrue(result["encouraging"])
        self.assertEqual(result["failed_directions"], [])
        self.assertEqual(len(result["contrasts"]), 13)
        for k in ("r3-r1", "r5-r3"):
            self.assertEqual(result["increments"]["carry"][k]["mean"], "2")
            self.assertEqual(result["increments"]["reset"][k]["mean"], "1")
        self.assertEqual(result["increments"]["reassign"]["r3-r1"]["mean"], "-1")
        self.assertEqual(result["contrasts"]["carry-r3-r1-vs-reassign"]["mean"], "3")
        self.assertEqual(result["contrasts"]["carry-r5-vs-rotated"]["mean"], "1")

    def test_support_and_single_deletion(self):
        for n in (0, 1, 2):
            result = compare(fixture(n))
            self.assertFalse(result["encouraging"])
            self.assertTrue(result["insufficient_support"])
        self.assertEqual(compare(fixture(1))["contrasts"]["carry-r5-r3"]["drop_episode"], [None])
        self.assertFalse(compare(fixture(2))["failed_directions"])
        self.assertTrue(compare(fixture(8))["encouraging"])

    def test_one_episode_drives_apparent_advantage(self):
        scores = fixture()
        for row in scores[1:]:
            row["last"] = Q(4)
        result = compare(scores)
        key = "carry-r5-vs-last"
        self.assertFalse(result["encouraging"])
        self.assertEqual(result["failed_directions"], [key])
        contrast = result["contrasts"][key]
        self.assertEqual(contrast["mean"], "4/3")
        self.assertEqual(contrast["by_episode"], ["4", "0", "0"])
        self.assertEqual(contrast["drop_episode"], ["0", "2", "2"])
        self.assertEqual(contrast["drop_sequence"], ["4/3"]*3)

    def test_one_sequence_drives_apparent_advantage(self):
        scores = fixture(5)
        for row in scores:
            row["0-carry-r5-matched"] = Q(10)
            row["fixed"] = Q(4)
        result = compare(scores)
        key = "carry-r5-vs-fixed"
        self.assertFalse(result["encouraging"])
        self.assertEqual(result["failed_directions"], [key])
        contrast = result["contrasts"][key]
        self.assertTrue(contrast["positive"])
        self.assertFalse(contrast["survives_deletions"])
        self.assertEqual(contrast["drop_sequence"], ["0", "3", "3"])
        self.assertEqual(contrast["drop_episode"], ["2"]*5)

    def test_no_rounding_or_non_strict_superiority(self):
        scores = fixture()
        eps = Q(1, 10**100)
        for row in scores:
            row["withdraw"] = Q(4)-eps
        result = compare(scores)
        self.assertTrue(result["encouraging"])
        self.assertEqual(result["contrasts"]["carry-r5-vs-withdraw"]["mean"], str(eps))
        for row in scores:
            row["withdraw"] += eps
        self.assertEqual(compare(scores)["failed_directions"], ["carry-r5-vs-withdraw"])

    def test_final_mismatched_history_is_not_the_reassigned_branch(self):
        scores = fixture()
        for row in scores:
            for p in range(3):
                row[f"{p}-carry-r5-rotated"] = Q(5)
        self.assertEqual(compare(scores)["failed_directions"], ["carry-r5-vs-rotated"])

    def test_control_increments_are_paired(self):
        scores = fixture()
        for row in scores:
            for p in range(3):
                row[f"{p}-reset-r3-matched"] = Q(2)
                row[f"{p}-reassign-r5-matched"] = Q(1)
        self.assertEqual(compare(scores)["failed_directions"],
                         ["carry-r3-r1-vs-reset", "carry-r5-r3-vs-reassign"])

    def test_direct_recalculation_of_each_deletion(self):
        scores = fixture(8)
        rng = Random(1312)
        for row in scores:
            for key in row:
                row[key] = Q(rng.randint(-90, 90), rng.randint(1, 24))
        result = compare(scores)
        expected = {}
        for i, row in enumerate(scores):
            for p in range(3):
                def value(branch, revision):
                    return row[f"{p}-{branch}-r{revision}-matched"]
                def record(name, difference):
                    expected.setdefault(name, {})[i, p] = difference
                for early, late in ((1, 3), (3, 5)):
                    k = f"carry-r{late}-r{early}"
                    carry = value("carry", late)-value("carry", early)
                    record(k, carry)
                    for branch in ("reset", "reassign"):
                        record(f"{k}-vs-{branch}", carry+value(branch, early)-value(branch, late))
                for method in ("fixed", "joint", "last", "refuse", "withdraw", "accept"):
                    record("carry-r5-vs-"+method, value("carry", 5)-row[method])
                record("carry-r5-vs-rotated", value("carry", 5)-row[f"{p}-carry-r5-rotated"])
        self.assertEqual(result["contrasts"].keys(), expected.keys())
        for key, pairs in expected.items():
            def avg(omit_e=None, omit_p=None):
                values = [d for (e, p), d in pairs.items() if e != omit_e and p != omit_p]
                return str(sum(values)/len(values))
            c = result["contrasts"][key]
            self.assertEqual(c["mean"], avg())
            self.assertEqual(c["drop_episode"], [avg(omit_e=i) for i in range(8)])
            self.assertEqual(c["drop_sequence"], [avg(omit_p=i) for i in range(3)])
            for position, val in pairs.items():
                i, p = position
                self.assertEqual(c["cells"][i][p], str(val))

    def test_invalid_roster_or_inexact_scores(self):
        for invalid in (fixture(9), [dict(fixture(1)[0], extra=Q())], [{}],
                        [dict(fixture(1)[0], joint=0.5)], [dict(fixture(1)[0], fixed=True)]):
            with self.assertRaises(ValueError):
                compare(invalid)


if __name__ == "__main__":
    unittest.main()
