"""Independent enumeration on synthetic panels, without trial files or model calls."""
from itertools import permutations
from math import fsum
import unittest

from agent.scientist.evidence_lab.screen_calibration import fit


def rule(gate=-10000, audit=-1000, carry=100, penalty=0):
    return dict(gate=gate, audit=audit, carry=carry, penalty=penalty)


def exhaustive(current, panels):
    """Evaluate full regret for each permissible integer, without threshold binning."""
    cases = []
    for panel in panels:
        for gains in panel:
            triples = list(permutations(gains, 3))
            weight = 1 / len(panels) / len(panel) / len(triples)
            for x, y, d in triples:
                x_bp, y_bp = x * 10000, y * 10000
                score = (current["carry"] * x_bp + (100-current["carry"]) * y_bp
                         - current["penalty"] * abs(x_bp-y_bp)) / 100
                cases.append((x_bp, score > current["audit"] + 1e-9, d, weight))

    def cost(gate):
        return fsum(w * (max(0., -d) if passed and x > gate + 1e-9 else max(0., d))
                    for x, passed, d, w in cases)

    original = current["gate"]
    selected, base = original, cost(original)
    minimum = base
    for threshold in range(original+1, 1001):
        loss = cost(threshold)
        if minimum - loss > 1e-12:
            minimum, selected = loss, threshold
    vetoed = [(w, d) for x, passed, d, w in cases if passed and original + 1e-9 < x <= selected + 1e-9]
    return dict(rule={**current, "gate": selected}, gain=base - minimum,
                changed=fsum(w for w, _ in vetoed), trials=len(cases),
                avoided=fsum(-w*d for w, d in vetoed if d < 0),
                missed=fsum(w*d for w, d in vetoed if d > 0))


class ScreenCalibration(unittest.TestCase):
    def check_all(self, current, panels):
        original = current.copy()
        found = fit(current, panels)
        expected = exhaustive(original, panels)
        self.assertEqual(current, original)
        self.assertEqual(found.keys(), expected.keys())
        self.assertEqual(found["rule"], expected["rule"])
        self.assertEqual(found["trials"], expected["trials"])
        for k in ("changed", "gain", "avoided", "missed"):
            self.assertAlmostEqual(found[k], expected[k], delta=1e-12, msg=k)
        self.assertAlmostEqual(found["gain"], found["avoided"]-found["missed"], delta=1e-12)
        return found

    def test_exhaustive_with_signed_penalties_and_distinct_incumbents(self):
        blocks = [[(-.0315, .09, -.05, .01), (.01, .03, -.18)],
                  [(.02361, -.015, -.015, 0)]]
        for spec in (rule(-10000, 0, 50, 10), rule(-321, -25, 25, -100),
                     rule(-150, 40, 65, 50), rule(0, 0, 0, 0), rule(1000, 0, 100, 100)):
            with self.subTest(spec=spec):
                self.check_all(spec, blocks)

    def test_equal_weight_per_block_then_pair_then_triple(self):
        # The small panel contributes 1/2 even though it has only 6 of 126 triples.
        # With equal weight per triple the opposite decision would be preferred.
        blocks = [[(0., -.6, -.6)], [(0., .3, .3, .3, .3), (0., .2, .2, .2, .2)]]
        found = self.check_all(rule(), blocks)
        self.assertEqual(found["rule"]["gate"], 0)
        self.assertEqual(found["trials"], 126)
        self.assertAlmostEqual(found["avoided"], .1)
        self.assertAlmostEqual(found["missed"], .025)
        self.assertAlmostEqual(found["gain"], .075)
        self.assertAlmostEqual(found["changed"], 1/6 + 1/10)
        self.assertEqual(fit(rule(), [blocks[1][::-1], blocks[0]]), found)

    def test_integer_boundaries_tolerance_and_upper_limit(self):
        # Only a first-family gain above -0.1 passes this synthetic audit.
        for x, expected in ((-.05001, -500), (0., 0), (.01, 100),
                            (.01 + 5e-14, 100), (.01 + 2e-13, 101),
                            (.099901, 1000), (.1, 1000), (.100001, -10000)):
            with self.subTest(x=x):
                found = self.check_all(rule(), [[(x, -.8, -.8)]])
                self.assertEqual(found["rule"]["gate"], expected)
                self.assertAlmostEqual(found["gain"], 0. if expected == -10000 else .8/3)

    def test_audit_vetoes_and_existing_gate_are_never_counted_as_new_savings(self):
        for spec in (rule(audit=0), rule(gate=0), rule(gate=500)):
            self.assertEqual(self.check_all(spec, [[(0., -.8, -.8)]])["changed"], 0.)
        # Relaxing the incumbent would improve this case, but calibration only tightens it.
        self.assertEqual(self.check_all(rule(gate=0), [[(0., .5, .5)]])["rule"]["gate"], 0)

    def test_tied_baseline_and_tied_optima_choose_smallest_change(self):
        for panels in ([[(0., 0., 0.)]], [[(0., -.3, -.3), (0., .3, .3)]]):
            r = self.check_all(rule(), panels)
            self.assertEqual(r["rule"], rule())
            self.assertEqual(r["changed"], 0.)
        result = self.check_all(rule(), [[(-.05, -.6, -.6), (.01, -.3, -.3), (.01, .3, .3)]])
        self.assertEqual(result["rule"]["gate"], -500)
        self.assertAlmostEqual(result["gain"], .6/9)

    def test_can_cross_an_initial_loss_to_reach_global_optimum(self):
        result = self.check_all(rule(), [[(-.05, .2, .2), (.07, -.6, -.6)]])
        self.assertEqual(result["rule"]["gate"], 700)
        self.assertAlmostEqual(result["missed"], .2/6)
        self.assertAlmostEqual(result["avoided"], .6/6)

    def test_neutral_evaluation_counts_as_a_changed_action_without_cost(self):
        result = self.check_all(rule(), [[(0., 0., -.6)]])
        self.assertEqual(result["trials"], 6)
        self.assertAlmostEqual(result["changed"], 4/6)
        self.assertAlmostEqual(result["avoided"], .6 * 2/6)
        self.assertEqual(result["missed"], 0.)

    def test_no_past_data_and_incomplete_panels(self):
        current = rule(-300, 10, 20, -15)
        self.assertEqual(fit(current, []), dict(rule=current, gain=0., avoided=0., missed=0.,
                                               changed=0., trials=0))
        for blocks in ([[]], [[(.1, -.1)]], [[(1, 0, -1)], []]):
            with self.subTest(blocks=blocks), self.assertRaises(ValueError):
                fit(current, blocks)
