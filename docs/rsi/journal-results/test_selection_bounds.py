"""Attainable single-contrast cases and strict cancellation examples."""

import unittest
from copy import deepcopy
from itertools import product

import selection_bounds as s
from selection_bounds import r


def example():
    menu = {
        "primary": ["01"] * 24,
        "approval": ["01"] * 24,
        "selectors": {name: str(i % 2) * 24 for i, name in enumerate(r.REF)},
    }
    draft = {
        "choices": {source: ["0" * 24] * 5 for source in r.ORDER.values()},
        "paths": {method: [[0, None, "keep", 0, [0, -1]] for _ in range(4)] for method in ("active", *r.NAMED)},
    }
    return menu, {arm: deepcopy(draft) for arm in r.ARMS}


class BoundsTests(unittest.TestCase):
    def test_cancel_between_blocks(self):
        a = (1, -1, 0, 0, 0, 0, 0, 0)
        b = tuple(-x for x in a)
        values = {(p, q): (b if p % 2 else a) for p in range(8) for q in [0, 1]}
        out = s.bounds("x", values, range(8), [0, 1])
        self.assertEqual(out["max_numerator"], 0)
        self.assertEqual(out["block_nonzero"], 8)
        self.assertEqual(out["cell_nonzero"], 16)
        self.assertEqual(out["journal_nonzero"], 0)
        self.assertIn("invariant", out["necessary_failures"])

    def test_materiality(self):
        cells = {(b, j): (1, -1, 0, 0, 0, 0, 0, 0) for b in r.BLOCKS for j in (5, 6)}
        expected = s.bounds("learn/benefit", cells, r.BLOCKS, (5, 6))
        self.assertEqual(expected["necessary_failures"], ["below resolution"])
        self.assertEqual(expected["smallest_leave_block_max"], 14 * s.SPAN)
        self.assertEqual(expected["smallest_leave_journal_max"], 8 * s.SPAN)
        self.assertEqual(expected["max_numerator"], 16 * s.SPAN)

    def test_box(self):
        v = (3, -7, 10, -6, 0, 0, 0, 0)
        extreme = [s.dot(v, values) for values in product([4 * s.FLOOR, 4 * s.CEILING], repeat=8)]
        self.assertEqual(max(extreme), s.upper(v))
        self.assertEqual(min(extreme), -s.upper(v))
        with self.assertRaises(ValueError):
            s.upper((1, 0, 0, 0, 0, 0, 0, 0))
        with self.assertRaises(ValueError):
            s.dot(v, [0] * 8)

    def test_crossed_selectors(self):
        menu, programs = example()
        a = programs["matched"]
        a["choices"]["approval"][3] = "1" * 12 + "0" * 12
        a["choices"]["adapted"][3] = "1" * 6 + "0" * 18
        a["paths"]["active"][2] = [0, None, "install", 3, [0, 1]]
        a["paths"]["active"][3] = [3, 0, "restore", 0, [0, -1, 1]]
        coefficients, detail, measures = s.basis(menu, programs)
        change = s.transitions(detail["matched"], measures["matched"])
        truth = [4 * s.FLOOR, 4 * s.CEILING] + [4 * s.FLOOR] * 6
        self.assertEqual(s.dot(coefficients["step/approval_3"], truth), s.SPAN * 288)
        self.assertEqual(s.dot(coefficients["step/native_3"], truth), s.SPAN * 144)
        self.assertEqual(s.dot(coefficients["step/native_4"], truth), -s.SPAN * 144)
        self.assertEqual(change[3]["Y_different_slots"], 6)
        self.assertEqual(change[3]["P_nonzero"], 1)
        self.assertEqual(change[4]["active_0"], 1)
        self.assertEqual(change[4]["incumbent_uses_last_draft"], 1)

    def test_slot_movement_without_net_change(self):
        m, p = example()
        p["matched"]["choices"]["adapted"][2] = "0" * 12 + "1" * 12
        p["matched"]["choices"]["adapted"][3] = "1" * 12 + "0" * 12
        v, a, b = s.basis(m, p)
        step = s.transitions(a["matched"], b["matched"])[3]
        self.assertEqual(step["Y_different_slots"], 24)
        self.assertEqual(step["Y_cancels"], 1)
        self.assertEqual(s.upper(v["step/adapted_3"]), 0)

    def test_invalid_keys(self):
        for x in ("", "A" * 64, "z" * 64, "a" * 63):
            with self.assertRaises(ValueError):
                s.validate(x)
        with self.assertRaises(ValueError):
            s.selected(["01"] * 24, "2" * 24)


if __name__ == "__main__":
    unittest.main()
