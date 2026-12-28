"""Synthetic fixtures for blind assignment. No metadata files required."""

from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import unittest


_spec = spec_from_file_location("_assignment", Path(__file__).with_name("check_assignment.py"))
_checker = module_from_spec(_spec)
_spec.loader.exec_module(_checker)


def pin(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def token(n):
    return f"{n:064x}"


def example():
    # Hash residues span all ten buckets. Identifiers 10 and 2 have opposite
    # lexical and numeric order. Two journals have the same year profile.
    inventory = {
        2: (2007, 0), 10: (2006, 0), 21: (2007, 0), 3: (2008, 1),
        4: (2008, 2), 5: (2002, 3), 6: (2001, 4), 7: (2009, 5),
        8: (2007, 6), 9: (2007, 7), 11: (2000, 8), 12: (2005, 9),
    }
    rows = {str(i): (year, token(j), token(100+i), token(800+i) if i in (2, 5, 8) else "")
            for i, (year, j) in inventory.items()}
    rows.update({
        "31": (None, "", token(201), token(301)),
        "32": (2001, "", "", token(302)),
        "33": (2002, token(2), "", token(303)),
        "34": (2003, token(5), token(202), token(304)),
        "35": (2004, token(4), token(202), token(305)),
        "36": (2005, token(3), token(201), token(305)),
        "37": (2006, token(7), token(203), token(306)),
        "38": (2007, token(8), token(203), token(306)),
        "39": (2008, token(1), token(204), token(301)),
        "40": (2009, token(1), token(205), token(302)),
        "41": (2010, token(2), token(206), token(303)),
        "42": (2011, token(3), token(207), token(304)),
    })
    expected = dict(fit=["10", "2", "21", "3"], development=["4", "5"],
                    calibration=["6", "7"], evaluation=["11", "12", "8", "9"])
    fingerprints = {p: pin([[i, *rows[i]] for i in ids]) for p, ids in expected.items()}
    journals = dict(fit=[[[2006, 1], [2007, 2]], [[2008, 1]]],
                    development=[[[2008, 1]], [[2002, 1]]],
                    calibration=[[[2001, 1]], [[2009, 1]]],
                    evaluation=[[[2007, 1]], [[2007, 1]], [[2000, 1]], [[2005, 1]]])
    reasons = dict(absent=1, date=1, venue=1, title=1, prior_title=2,
                   repeated_title=3, repeated_doi=4)
    flow = dict(queried=25, returned=24, kept=12, excluded=reasons, missing_doi=9,
                repeated_title_rows=6, repeated_doi_rows=12, fingerprints=fingerprints,
                groups_pin=pin(journals), extra_history="ignored")
    return ["30", *rows], {token(202)}, rows, flow, journals


class AssignmentTests(unittest.TestCase):
    def test_priority_and_order(self):
        batch, prior, rows, report, journals = example()
        self.assertIsNone(_checker.verify_assignment(batch, prior, rows, report, journals))
        del report["groups_pin"]
        _checker.verify_assignment(batch[::-1], prior, rows, report, journals)

    def test_empty_response(self):
        groups = dict(fit=[], development=[], calibration=[], evaluation=[])
        flow = dict(queried=1, returned=0, kept=0, missing_doi=0, excluded={"absent": 1},
                    repeated_title_rows=0, repeated_doi_rows=0,
                    fingerprints={p: pin([]) for p in groups})
        _checker.verify_assignment(["1"], set(), {}, flow, groups)

    def test_malformed_input(self):
        for row in [(2000, "", ""), (2027, "", "", ""), (True, "", "", ""),
                    (None, "bad", "", ""), (None, "", "f"*63, ""), (None, "", "", 2)]:
            arguments = example()
            arguments[2]["31"] = row
            with self.subTest(row=row), self.assertRaises(ValueError):
                _checker.verify_assignment(*arguments)
        for invalid in ("2", "030", 30, "0"):
            arguments = example()
            arguments[0][0] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                _checker.verify_assignment(*arguments)
        arguments = example()
        arguments[2]["90"] = (None, "", "", "")
        with self.assertRaises(ValueError):
            _checker.verify_assignment(*arguments)

    def test_membership_change_without_count_change(self):
        arguments = example()
        rows = arguments[2]
        rows["8"], rows["9"] = rows["9"], rows["8"]
        with self.assertRaisesRegex(ValueError, "fingerprints"):
            _checker.verify_assignment(*arguments)

    def test_group_order_and_hash(self):
        arguments = example()
        arguments[4]["development"].reverse()
        arguments[3]["groups_pin"] = pin(arguments[4])
        with self.assertRaisesRegex(ValueError, "calendar"):
            _checker.verify_assignment(*arguments)
        arguments = example()
        arguments[3]["groups_pin"] = token(0)
        with self.assertRaisesRegex(ValueError, "groups_pin"):
            _checker.verify_assignment(*arguments)

    def test_field_tampering(self):
        for name in ("queried", "returned", "kept", "missing_doi", "repeated_title_rows",
                     "repeated_doi_rows", "excluded", "fingerprints"):
            args = example()
            args[3][name] = {}
            with self.subTest(field=name), self.assertRaises(ValueError):
                _checker.verify_assignment(*args)
        args = example()
        args[3]["excluded"]["date"] = True
        with self.assertRaises(ValueError):
            _checker.verify_assignment(*args)

    def test_wrong_history(self):
        args = example()
        args[1].clear()
        with self.assertRaises(ValueError):
            _checker.verify_assignment(*args)


if __name__ == "__main__":
    unittest.main()
