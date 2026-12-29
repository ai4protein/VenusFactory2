"""Hand checks of whole-block deletion on anonymous synthetic decisions."""

from copy import deepcopy
import unittest

from deletion import summarize


UNIT = 48 * 6_000_000**2 // 10_000
COST = [(10*UNIT, 6*UNIT, 13*UNIT)]*9
KEEP = "0"*84


def blank():
    return dict(review=["0"*9, "2"*9] + ["0"*9]*96,
                paths=[dict(shared=[KEEP]*5) for _ in range(24)])


def example():
    # Only the first journal ever changes an action. Writer block zero
    # sees block one's first offer in the first external slot.
    j = blank()
    j["review"][2+12] = "1"*9
    install, restore = "1" + KEEP[1:], "2" + KEEP[1:]
    j["paths"][0]["shared"] = [KEEP, install, KEEP, KEEP, install]
    j["paths"][1]["shared"] = [KEEP, restore, KEEP, KEEP, KEEP]
    j["paths"][2]["shared"] = [KEEP, KEEP, KEEP, KEEP, restore]
    return dict(periods=[[j], [blank(), blank()]]), [[COST], [COST, COST]]


class CompleteDeletionTests(unittest.TestCase):
    def test_pooled_and_separate_units(self):
        args = example()
        before = deepcopy(args)
        result = summarize(*args)
        self.assertEqual(args, before)
        self.assertTrue(result["exploratory"])
        self.assertFalse(result["changes_primary_decision"])
        self.assertEqual(len(result["deletions"]), 8)
        # Matched G1 and G4 both gain 4 over G0. The changes in the two
        # controls are +3 and -3. Their G4 gains over G0 are 0 and -3.
        amounts = dict(gate=4, change_reassigned=-3, change_absent=3,
                       final_reassigned=4, final_absent=7)
        for i, report in enumerate([result["full"], *result["deletions"]]):
            if i:
                self.assertEqual(report["deleted"], i-1)
            b, slots = (8, 84) if i == 0 else (7, 72)
            for data, n in zip([report["overall"], *report["periods"]], (3, 1, 2)):
                self.assertEqual((data["blocks"], data["offers_per_block"], data["journals"]),
                                 (b, slots, n))
                self.assertEqual(data["slots"], b*slots*n)
                active = int(n != 2 and i not in (1, 2))
                self.assertEqual(data["gains"],
                                 {k: active*v/(b*slots*n) for k, v in amounts.items()})
                for arm, changes in (("matched", [1, 1, 0, 1]),
                                     ("reassigned", [1, 1, 0, 0]),
                                     ("absent", [0, 0, 0, 1])):
                    for pair, changed in zip(data["adjacent"][arm], changes, strict=True):
                        same = b*slots*n - active*changed
                        self.assertEqual(pair, dict(same=same, fraction=same/(b*slots*n),
                                                    unchanged_blocks=b-active*changed))

    def test_last_donor_before_and_after_focal_block(self):
        j = blank()
        # The last offer for block three is draft 95. Block seven
        # instead ends at draft 83, whose benefit is negative.
        j["review"][2+95] = "1"*9
        j["review"][2+83] = "2"*9
        for block in (3, 7):
            j["paths"][3*block]["shared"][4] = KEEP[:-1] + "1"
        result = summarize(dict(periods=[[j], [j]]), [[COST], [COST]])
        self.assertEqual(result["full"]["overall"]["gains"]["gate"], 1/(8*84))
        for row in result["deletions"]:
            donor = row["deleted"]
            numerator = {3: -3, 6: 4, 7: 0}.get(donor, 1)
            self.assertEqual(row["overall"]["gains"]["gate"], numerator/(7*72))

    def test_action_change_can_tie_on_cost(self):
        d, _ = example()
        ties = [(9, 9, 9)]*9
        result = summarize(d, [[ties], [ties, ties]])["full"]["overall"]
        self.assertFalse(any(result["gains"].values()))
        self.assertEqual(result["adjacent"]["matched"][0]["unchanged_blocks"], 7)
        self.assertLess(result["adjacent"]["matched"][0]["fraction"], 1)

    def test_exact_integer_difference_on_large_background(self):
        d, _ = example()
        big = UNIT*10_000
        rows = [(big, big, big)]*8 + [(big, big-1, big)]
        data = summarize(d, [[rows], [rows, rows]])["full"]["overall"]
        self.assertEqual(data["gains"]["gate"], 10_000/(big*9*3*8*84))

    def test_invalid_input(self):
        d, t = example()
        with self.assertRaises(ValueError):
            summarize(d, t[::-1])
        with self.assertRaises(ValueError):
            summarize(d, [[[(0, 0, False)]*9], t[1]])
        for bad in ("3"*84, KEEP[:-1], 0):
            d["periods"][0][0]["paths"][0]["shared"][0] = bad
            with self.assertRaises(ValueError):
                summarize(d, t)
        d, t = example()
        d["periods"][0][0]["review"].pop()
        with self.assertRaises(ValueError):
            summarize(d, t)


if __name__ == "__main__":
    unittest.main()
