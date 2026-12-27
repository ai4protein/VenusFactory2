"""Mock generations over the public historical development matrix only."""
from contextlib import redirect_stdout
from copy import deepcopy
import io
import unittest

import bank
import check_returns as audit
import evaluation


def mock_ledger():
    base = bank.ac.parse(bank.ac.IDENTITY)
    signed = audit.wire(bank.ac.parse(bank.ac.SIGNED))
    options = [None, signed, audit.wire(dict(base, trial_delta=-1)),
               audit.wire(dict(base, trial_delta=["sub", "missed", "harmful"],
                               keep_delta=["sub", "premature", "kept_loss"]))]
    lines, usage = {}, {}
    for path in range(4):
        for k, arm in enumerate(("inherit", "sham", "restart", "repeat", "resetdraw")):
            line = []
            incumbent = signed
            for g in (range(1, 6) if k < 3 else (5,)):
                if arm in ("restart", "resetdraw"):
                    incumbent = signed
                slot = f"g{g}-p{path}-" + ("common" if g == 1 else arm)
                proposed = options[path if g == 1 else (g + 2 * path + k) % len(options)]
                if proposed and (g + path) % 2 and k < 3:
                    incumbent = proposed
                line.append(dict(slot=slot, generation=g, submitted=proposed, installed=incumbent))
                usage[slot] = dict(input_tokens=None, output_tokens=None, total_tokens=None,
                                   cached_input_tokens=None, reasoning_output_tokens=None,
                                   cost_usd=None, actual_model=None, https_retry=False,
                                   reconnections=0, error="timeout" if proposed is None else None)
            lines[f"{path}-{arm}"] = line
    return dict(usage=usage, lines=lines)


class Returns(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        batch, _ = bank.load()
        cls.batch = staticmethod(batch)
        cls.ledger = mock_ledger()
        with redirect_stdout(io.StringIO()):
            cls.report = evaluation.evaluate(batch, cls.ledger)

    def test_frozen_returns(self):
        summary = audit.verify(self.batch, self.ledger, self.report)
        self.assertEqual(summary["formulas"], 4)
        self.assertEqual(summary["behavior_hashes"], 4*2*3*3)
        self.assertEqual(summary["fit_returns"], 4*2*3*21)
        # Per panel there are 17 + 10 submitted and 15 + 6 installed
        # positions. Each contains five metrics for 1 + 3 + 4 means.
        self.assertEqual(summary["means"], 2*(17+10+15+6)*5*8)
        self.assertLessEqual(summary["max_abs_error"], 1e-12)

    def test_change_to_single_fit_rejected_even_if_mean_preserved(self):
        report = deepcopy(self.report)
        values = report["first"]["scores"]["original"]["0"]["linked"]["net"]
        values[0] += 1
        values[1] -= 1
        with self.assertRaisesRegex(ValueError, "first/original/0/linked"):
            audit.verify(self.batch, self.ledger, report)

    def test_changed_comparisons_and_shape_rejected(self):
        target = self.report["second"]["installed"]["comparisons"]["vs_sham"]["by_path"]
        for variant in (deepcopy(target), target[:-1]):
            if len(variant) == len(target):
                variant[2][1][4] += 1e-7
            with self.assertRaises(ValueError):
                list(audit.deviations(target, variant, "by_path"))

    def test_hidden_shift_in_generation_order_rejected(self):
        ledger = deepcopy(self.ledger)
        ledger["lines"]["1-inherit"].reverse()
        with self.assertRaisesRegex(ValueError, "generation order"):
            audit.verify(self.batch, ledger, self.report)
