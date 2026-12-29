"""Hand-computed synthetic contrasts for the independent arithmetic verifier."""

from copy import deepcopy
import unittest

from crosscheck_table import verify


ZERO = "0" * 84
ONE = "1" * 84
TWO = "2" * 84
FIRST = "1" + "0"*83
NAMES = ("step_1", "step_2", "step_3", "step_4", "gate", "change_reassigned",
         "change_absent", "review", "native", "native_vs_install",
         "native_vs_audit", "native_vs_shrunk")


def journal():
    # For costs (10, 4, 13), the initial and previous reviewers have
    # benefits 0, -27. Each set of four drafts yields 54, 0, -27, 6.
    review = ["0"*9, "2"*9] + ["1"*9, "0"*9, "2"*9, "1"+"0"*8]*24
    runs = dict(native="iirk", install="iiii", audit="irik", shrunk="iiir")
    shared = ([ZERO, FIRST, TWO, ONE, "1001"*21],
              [ZERO, ONE, ZERO, ZERO, TWO], [ZERO, TWO, ZERO, ZERO, FIRST])
    return dict(review=review, paths=[dict(shared=list(v), runs=dict(runs), follow="k"*84)
                                     for _ in range(8) for v in shared])


def fixture():
    # Matched gate benefits are 0, 54, -2268, 693, 1260. G1 to G4
    # controls change by -2961 and +2322. Native ends on G1, while
    # its three comparators end on G4, G3 and G2, respectively.
    expected = (54, -2322, 2961, 567, 1260, 4167, -1116, 504, 4536, 4032, 6804, 4536)
    decisions = dict(periods=[[journal()], [journal(), journal()]])
    large = 10**14
    terminal = [[[(10, 4, 13)]*9], [[(3, 9, 0)]*9, [(10*large, 4*large, 13*large)]*9]]
    panels = {k: [[x, -x, large*x] for _ in range(8)] for k, x in zip(NAMES, expected)}
    return decisions, terminal, panels


class TableTests(unittest.TestCase):
    def test_integer_contrasts_and_both_periods(self):
        triple = fixture()
        before = deepcopy(triple)
        self.assertIsNone(verify(*triple))
        self.assertEqual(triple, before)
        for key in NAMES:
            with self.subTest(key=key):
                wrong = deepcopy(triple[2])
                wrong[key][7][2] += 1
                with self.assertRaises(ValueError):
                    verify(*triple[:2], wrong)

    def test_skip_whole_focal_block_and_use_last_external_slot(self):
        j = journal()
        j["review"] = ["0"*9]*98
        # Last outside draft is slot 95 unless block seven is focal,
        # in which case it is slot 83. First outside slot skips block zero.
        for index, count in ((0, 1), (12, 2), (83, 4), (95, 8)):
            j["review"][index+2] = "1"*count + "0"*(9-count)
        for p in j["paths"]:
            p["runs"] = dict.fromkeys(p["runs"], "kkkk")
            p["shared"] = [ZERO, FIRST, ZERO, ZERO, "0"*83+"1"]
        panels = {k: [[0, 0] for _ in range(8)] for k in NAMES}
        for b in range(8):
            first, last = (2 if b == 0 else 1), (4 if b == 7 else 8)
            panels["step_1"][b][0] = first
            panels["step_2"][b][0] = -first
            panels["step_4"][b][0] = last
            panels["gate"][b][0] = last
        costs = [[(1, 0, 1)]*9]
        verify(dict(periods=[[j], [j]]), [costs, [[(1, 1, 1)]*9]], panels)

    def test_failures_repeats_and_multiple_restores(self):
        decisions, prices, panels = fixture()
        for seq in ("iftt", "itir", "ikkk"):
            decisions["periods"][0][0]["paths"][0]["runs"]["native"] = seq
            verify(decisions, prices, panels)
        decisions["periods"][0][0]["paths"][0]["runs"]["native"] = "iirr"
        for key in ("native", "native_vs_install", "native_vs_audit", "native_vs_shrunk"):
            panels[key][0][0] -= 4536
        verify(decisions, prices, panels)

    def test_wrong_order_invalid_codes_and_shapes(self):
        d, costs, panels = fixture()
        paths = d["periods"][0][0]["paths"]
        for seq in ("riki", "irri", "ikk", "ik?i"):
            paths[0]["runs"]["native"] = seq
            with self.assertRaises(ValueError):
                verify(d, costs, panels)
        paths[0]["runs"]["native"] = "iirk"
        paths[0]["shared"][0] = "3" + ZERO[1:]
        with self.assertRaises(ValueError):
            verify(d, costs, panels)
        paths[0]["shared"][0] = ZERO
        for replacement in (costs[::-1], [costs[0]], [[[(True, 4, 13)]*9], costs[1]]):
            with self.assertRaises(ValueError):
                verify(d, replacement, panels)
        panels["step_1"][0][0] = 54.0
        with self.assertRaises(ValueError):
            verify(d, costs, panels)
        del panels["step_1"]
        with self.assertRaises(ValueError):
            verify(d, costs, panels)


if __name__ == "__main__":
    unittest.main()
