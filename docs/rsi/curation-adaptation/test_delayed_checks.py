"""Small examples of paired decision grades, independent of the assessment files."""
import unittest

from delayed_checks import errors


class Signal(unittest.TestCase):
    def setUp(self):
        self.delayed = dict(n=11, optimal=8, missed=2, bad_install=1, no_alternative=1, equal=4)
        self.target = dict(n=11, optimal=7, missed=1, bad_return=2, bad_install=1, no_alternative=1, equal=3)
        self.pairs = {
            ("optimal", "optimal"): 5, ("optimal", "bad_return"): 2, ("optimal", "missed"): 1,
            ("bad_install", "bad_install"): 1, ("missed", "optimal"): 2,
        }

    def test_direction(self):
        p = errors(self.pairs, self.delayed, self.target)
        self.assertEqual((p["both_errors"], p["only_delayed_error"], p["only_target_error"]), (1, 2, 3))
        self.assertEqual((p["unflagged_bad_return"], p["unflagged_bad_install"]), (2, 0))
        self.assertEqual(p["target_inferior_return"], 0)
        self.assertEqual(p["no_alternative"], 1)

    def test_no_target_error(self):
        item = dict(n=2, optimal=2, no_alternative=0, equal=2)
        p = errors({("optimal", "optimal"): 2}, item, item)
        self.assertEqual((p["only_delayed_error"], p["only_target_error"], p["both_errors"]), (0, 0, 0))

    def test_incomplete_grade(self):
        del self.pairs["missed", "optimal"]
        with self.assertRaises(ValueError):
            errors(self.pairs, self.delayed, self.target)

    def test_conflicting_options(self):
        for change in (dict(no_alternative=2), dict(equal=8)):
            with self.assertRaises(ValueError):
                errors(self.pairs, self.delayed, dict(self.target, **change))

    def test_incorrect_label(self):
        self.pairs["best", "optimal"] = 1
        with self.assertRaises(ValueError):
            errors(self.pairs, self.delayed, self.target)


if __name__ == "__main__":
    unittest.main()
