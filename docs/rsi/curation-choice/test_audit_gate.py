"""Hand-calculated fixtures for audit_gate. No experiment files are read."""

from fractions import Fraction as F
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import unittest


_spec = spec_from_file_location("_local_audit_gate", Path(__file__).with_name("audit_gate.py"))
_gate = module_from_spec(_spec)
_spec.loader.exec_module(_gate)
choice, measures = _gate.choice, _gate.measures


def _losses(*tenths):
    return [100_000 * amount for amount in tenths]


class TestAuditGate(unittest.TestCase):
    def test_matched_and_global_means(self):
        # Adopt, adopt (tied with revert), hold (tied with adopt).
        history = [
            [_losses(6, 1, 2), _losses(2, 5, 1)],
            [_losses(4, 2, 2), _losses(6, 3, 5)],
            [_losses(1, 1, 9), _losses(4, 1, 9)],
        ]
        screen = _losses(5, 1, 1)
        actual = measures(screen, history)
        expected = dict(h=F(1, 2), a=F(1, 10), r=F(1, 10),
                        x=F(2, 5), y=F(2, 5), w=F(1), n=F(2),
                        ma=F(0), mr=F(1, 10), ba=F(-7, 20), br=F(-1, 5),
                        ga=F(1, 10), gr=F(-1, 10), ua=F(-2, 15), ur=F(-1, 30),
                        ea=F(3, 20), er=F(0), fa=F(0), fr=F(1, 5))
        self.assertEqual(actual, expected)
        self.assertTrue(all(type(x) is F for x in actual.values()))
        self.assertEqual(choice(dict(adopt="ea", revert="fr"), screen, history), 2)
        self.assertEqual(measures(screen, history[::-1]), expected)

    def test_missed_opportunity_uses_selected_action_not_hold(self):
        screen = _losses(6, 5, 1)
        audit = [400_000, 450_000, 700_000]
        fields = measures(screen, [[screen, audit]])
        self.assertEqual(fields["w"], 2)
        self.assertEqual(fields["er"], F(3, 10))
        self.assertEqual(fields["fa"], F(1, 4))
        self.assertEqual(fields["fr"], 0)
        self.assertEqual(fields["ea"], 0)
        self.assertEqual(fields["ma"], F(-1, 20))

    def test_hold_and_empty_strata(self):
        tied = _losses(1, 1, 1)
        row = [tied, _losses(8, 3, 1)]
        matched = measures(tied, [row])
        self.assertEqual(matched["w"], 0)
        self.assertEqual(matched["fa"], F(1, 2))
        self.assertEqual(matched["fr"], F(7, 10))
        unmatched = measures(_losses(4, 3, 2), [row])
        self.assertEqual(unmatched["ga"], F(1, 2))
        self.assertEqual(unmatched["ur"], F(7, 10))
        for key in ("n", "ma", "mr", "ba", "br", "ea", "er", "fa", "fr"):
            self.assertEqual(unmatched[key], 0)
        self.assertTrue(all(v == 0 for v in measures([0, 0, 0], []).values()))

    def test_scores_and_tie_order(self):
        def decide(a, r):
            return choice(dict(adopt=a, revert=r), [500_000, 0, 1_000_000], [])

        self.assertEqual(decide(0, 0), 0)
        self.assertEqual(decide("y", 0), 0)
        self.assertEqual(decide(["abs", "y"], "x"), 1)
        self.assertEqual(decide(["ifpos", "n", 1, 0], ["max", "y", "x"]), 2)
        self.assertEqual(decide(["min", 1, "x"], ["ifpos", "x", 1, 0]), 2)
        self.assertEqual(decide(["sub", ["mul", 8, 8], 2], ["mul", 4, 8]), 2)
        self.assertEqual(decide(["add", ["mul", -8, 8], 4], 0), 0)
        self.assertEqual(decide(["div", 1, ["div", 0.000001, 2]], 0), 0)
        self.assertEqual(decide(["div", -0.000001, -0.000001], 1), 1)
        self.assertEqual(decide(0.3, ["add", 0.1, 0.2]), 1)


if __name__ == "__main__":
    unittest.main()
