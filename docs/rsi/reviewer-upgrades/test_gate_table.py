from unittest import TestCase

from contest import decide
from gate_losses import CELL, UNIT, close
from gate_table import arm_table, components, contrasts, criteria, table
from test_contest import experiment


class Estimands(TestCase):
    def test_ties_and_masks(self):
        ledger, panel = experiment()
        journal = decide(ledger, panel)
        all_tied = close(ledger, journal, [(4, 4, 4)]*9)
        self.assertEqual(set(components(all_tied[:3]).values()), {0})
        col = arm_table([all_tied], 0)
        self.assertEqual(col["follow"]["n"], 8*84)
        self.assertEqual(col["all_steps"]["n"], 8*4)
        self.assertEqual(col["all_steps"]["failed"], 8)
        self.assertEqual(col["all_steps"]["material"], [0, 0, 0])
        self.assertEqual(col["shared"][0]["available"], [672, 336, 336])
        self.assertAlmostEqual(col["grid"][1], 10000*36/CELL)

    def test_integer_scales(self):
        ledger, panel = experiment()
        journal = decide(ledger, panel)
        sample = close(ledger, journal, [(0, 1, 3)]*9)
        contrasts_by_name = contrasts([sample, sample, sample])
        expected = dict(step_1=0, step_2=0, step_3=0, step_4=-21*18,
                        gate=-21*18, change_absent=0, change_reassigned=0,
                        review=-84*18, native=0, native_vs_install=84*18,
                        native_vs_audit=0, native_vs_shrunk=0)
        self.assertEqual(set(contrasts_by_name), set(expected))
        for k, x in expected.items():
            self.assertEqual(contrasts_by_name[k], [[x]*3]*8, k)
        z = table([sample])
        for a in z.values():
            self.assertAlmostEqual(a["direct"][4], 27*10000/CELL)
            self.assertAlmostEqual(a["shared"][4]["loss"], 10000*(9*84+21*18)/UNIT)
        fake = dict(positive=True, mean=2, periods=[1,2], omit=[1]*8)
        outcome = criteria(dict.fromkeys(expected, fake), z, {"eligible":[True]*3})
        self.assertFalse(outcome["passes"])
        self.assertFalse(outcome["tests"]["actions"])
        self.assertFalse(outcome["rollback"])
