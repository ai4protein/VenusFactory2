"""Check that held scores must agree with both original reporting formats."""
from fractions import Fraction
from unittest.mock import patch
import unittest

import assessment as a
import intervention as m
import records
import results


def generated():
    ledger = a.Ledger()
    headings = []
    transfer = []
    for g in range(3):
        for block in range(12):
            for arm in range(3):
                for h in range(m.PLACES[g]):
                    for turn in range(1, 6):
                        if h == 0:
                            ledger.paths[(g, block, 0, arm, "native"), turn] = (
                                (turn+block+arm+10)*m.HISTORIES[g]*a.UNIT[g]//40)
                        ledger.paths[(g, block, h, arm, "judge"), turn] = (
                            (turn+h+block+6)*m.HISTORIES[g]*a.UNIT[g]//40)
                    if g:
                        d = 5*a.UNIT[g]*m.HISTORIES[g]
                        for t in range(6):
                            u = 5*ledger.paths[(g, block, 0, arm, "native"), t] if t else 0
                            c = sum(ledger.paths[(g, block, h, arm, "judge"), j] for j in range(1, 6))
                            transfer.append((m.PANELS[g], block, h, m.ARMS[arm], t, d, c, u))
    for arm in range(3):
        for t in range(6):
            n = sum(ledger.paths[(0, block, 0, arm, "native"), t] for block in range(12)) if t else 0
            c = sum(ledger.paths[(0, block, 0, arm, "judge"), j] for block in range(12) for j in range(1, 6))
            den = a.UNIT[0]*147*12
            headings.append((m.ARMS[arm], t, f"{c/(5*den):.9f}", f"{n/den:.9f}"))
    data = {
        records.A/"trajectories.csv": results.table(("history", "generation", "judge", "native"), headings),
        records.B/"by_position.csv": results.table(
            ("topic", "block", "offset", "arm", "generation", "denominator", "judge", "native"), transfer)
    }
    return ledger, data


class Formats(unittest.TestCase):
    def test_both_studies(self):
        ledger, files = generated()
        with patch.object(records, "blob", side_effect=files.__getitem__):
            check = ledger.reconcile()
        self.assertEqual(check["heading_scores"], 18)
        self.assertEqual(check["citation_scores"], 2592)
        self.assertEqual(ledger.value(0, 0, 0, 0, "native", 1), Fraction(11, 40))

    def test_detect_one_changed_utility(self):
        for g, offset, role in ((0, 0, "native"), (0, 0, "judge"), (1, 4, "judge"), (2, 0, "native")):
            ledger, files = generated()
            ledger.paths[(g, 9, offset, 1, role), 3] += 500
            with patch.object(records, "blob", side_effect=files.__getitem__):
                with self.assertRaises(ValueError):
                    ledger.reconcile()

    def test_duplicate_position_row(self):
        ledger, files = generated()
        key = records.B/"by_position.csv"
        lines = files[key].splitlines(keepends=True)
        lines[-1] = lines[1]
        files[key] = b"".join(lines)
        with patch.object(records, "blob", side_effect=files.__getitem__):
            with self.assertRaises(ValueError):
                ledger.reconcile()

    def test_predecision_sources_from_frozen_study(self):
        self.assertEqual(records.pin(records.A/"writing.lock"), records.WRITING)
        self.assertEqual(records.pin(records.B/"support.lock"), records.SUPPORT)
        self.assertEqual(records.pin(records.B/"projection.lock"), records.PROJECTION)
        archive = records.load(records.A/"sealed.json")["commitments"]
        self.assertEqual(len(archive["support"]), 4)
        self.assertEqual(len(archive["endpoint"]), 4)
        self.assertEqual(set(records.load(records.B/"questions_support.json")), set(m.PANELS[1:]))
        self.assertEqual(len(records.keys(records.LOGIC)), len(records.LOGIC))


if __name__ == "__main__":
    unittest.main()
