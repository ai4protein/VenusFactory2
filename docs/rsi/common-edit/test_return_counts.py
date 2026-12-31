"""The rare event is a performed harmful return, not an available harmful option."""
from types import SimpleNamespace
import unittest

import return_counts as screen


def state(back, install, action, previous=2):
    return SimpleNamespace(ranks=(0, 1, previous), action=action, install_score=(0, install, back),
                           observation=SimpleNamespace(now=(0, 1, 2)))


class Opportunities(unittest.TestCase):
    def test_choices(self):
        cases = [(10, 11, 1, "higher_install"), (10, 10, 1, "equal_install"), (-1, -2, 0, "negative"),
                 (0, -1, 0, "zero"), (4, 1, 2, "chosen")]
        for x, y, a, category in cases:
            flags = screen.conditions(state(x, y, a), [2, 2, 1])
            self.assertIn("loss", flags)
            self.assertIn(category + "_loss", flags)
            self.assertEqual("chosen_loss" in flags, a == 2)
            self.assertEqual("positive" in flags, x > 0)

    def test_status(self):
        missing = screen.conditions(state(None, 1, 1, None), [2, 2, 1])
        self.assertEqual(missing, ["turn", "no_return"])
        gain = screen.conditions(state(1, -1, 2), [1, 2, 3])
        self.assertIn("chosen_gain", gain)
        tie = screen.conditions(state(1, -1, 2), [2, 2, 2])
        self.assertIn("chosen_tie", tie)
        with self.assertRaises(ValueError):
            screen.conditions(state(0, 0, 2), [2, 2, 2])
        with self.assertRaises(ValueError):
            screen.conditions(state(1, 0, 0), [2, 2, 1])


if __name__ == "__main__":
    unittest.main()
