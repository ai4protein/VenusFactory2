from collections import Counter
from unittest import TestCase

from scripts.evidence_lab import review_headroom as audit


class DescriptiveBoundTests(TestCase):
    def test_duplicate_signals_and_ambiguity(self):
        data = Counter({(1, 2, 5): 2, (1, 2, -3): 5, (3, 4, -11): 2,
                        (1, 2, 0): 1, (7, 4, 2): 2, (0, 1, -6): 8})
        self.assertEqual(audit.ceiling(data), dict(keys=3, ambiguous=1, floor=10,
                                                   continue_cost=37, withdraw_cost=14))

    def test_separate_halves_have_more_information(self):
        a = Counter({(1, 0, -4): 3})
        b = Counter({(1, 0, 6): 3})
        self.assertEqual(audit.ceiling(a+b)["floor"], 12)
        self.assertEqual(audit.ceiling(a)["floor"]+audit.ceiling(b)["floor"], 0)

    def test_upper_bound_excludes_rejections(self):
        self.assertFalse(any(audit.ceiling(Counter({(-2, 1, 9): 1, (0, 2, -3): 1})).values()))
