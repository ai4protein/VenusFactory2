from unittest import TestCase
import roster as r


class Mock:
    ncols = 2

    def __init__(self, numbers):
        self.numbers = numbers
        self.nrows = len(numbers)

    def cell_value(self, row, col):
        if col != 0:
            raise AssertionError("unexpected column")
        return self.numbers[row]


class TestRoster(TestCase):
    def test_ids_only(self):
        x, d = r.select(Mock(["PMID", 35.0, "110", " 110 ", 0, True, "x", "034", 35, 3.5, 21]))
        self.assertEqual(x, ["21"])
        self.assertEqual(d["invalid"], 5)
        self.assertEqual(d["distinct"], 3)
        self.assertEqual(d["duplicate_keys"], 2)
        self.assertEqual(d["duplicate_rows"], 4)

    def test_order_not_preserved(self):
        x = [45, 32, 19, 57, 95]
        a = r.select(Mock(["PMID", *x]))
        b = r.select(Mock(["PubMed ID", *reversed(x)]))
        self.assertEqual(a, b)

    def test_require_identifier_header(self):
        with self.assertRaises(ValueError):
            r.select(Mock(["Class", 37]))
