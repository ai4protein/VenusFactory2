"""Offline diagnostics on fabricated gains and a fully synthetic sealed archive."""
from itertools import product
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.evidence_lab import memory_capacity as cap


def block(*cases):
    return [list(cases)]


def diagnostics(*blocks):
    return cap.diagnostics(list(blocks), {"1": cap.gate.AVERAGE})


class Capacity(unittest.TestCase):
    def test_cell_probabilities_and_mass(self):
        table = cap.cell_statistics([block((1, 1, 1), (2, 3, 0), (3, 4, 7), (3, 4, -4))])
        self.assertEqual(table["++"], dict(n=4, positive=2, negative=1, zero=1,
                                            p_positive=.5, p_negative=.25, mean_z_bp=1,
                                            benefit_bp=8, harm_bp=4))
        self.assertIsNone(table["00"]["mean_z_bp"])
        self.assertIsNone(table["--"]["p_positive"])
        self.assertEqual(table["-+"]["harm_bp"], 0)

    def test_minimum_matches_all_512_binary_decisions(self):
        samples = [(i, j, 10*(i-j)+k) for i, j in product((-1, 0, 1), repeat=2) for k in (-13, 7)]
        result = diagnostics(block(*samples[:9]), block(*samples[9:]))
        risks = [sum(max(0, z)-action[cap.gate.cell(x, y)]*z for x, y, z in samples)
                 for action in product((0, 1), repeat=9)]
        self.assertEqual(result["posthoc_fixed"]["regret_pp"], min(risks)/1800)
        self.assertEqual(result["retain_all"]["regret_pp"], risks[0]/1800)
        self.assertEqual(result["accept_all"]["regret_pp"], risks[-1]/1800)

    def test_mean_can_beat_every_fixed_binary_map(self):
        # Same signs, different magnitudes and opposite z. The constant class
        # must pay one of these losses, whereas the initial rule pays neither.
        result = diagnostics(block((-1, 2, 100)), block((-2, 1, -100)))
        self.assertEqual(result["g0"]["regret_pp"], 0)
        self.assertEqual(result["posthoc_fixed"]["mapping"]["-+"], "retain")
        self.assertEqual(result["posthoc_fixed"]["gain_vs_g0_pp"], -.5)
        self.assertEqual(result["leave_one_triple_out"]["regret_pp"], 1)

    def test_entire_triple_omitted_and_ties_revert_to_mean(self):
        groups = [[[(1, -2, x), (2, -1, x)] for _ in range(6)] for x in (300, -200, 200)]
        result = diagnostics(*groups)
        fold = result["leave_one_triple_out"]
        self.assertEqual(fold["mappings"][0]["+-"], "mean")
        self.assertEqual(fold["mappings"][0]["--"], "mean")
        self.assertEqual(fold["by_triple_pp"][0], 1.5)
        self.assertEqual(fold["mappings"][1]["+-"], "accept")
        groups[0][0][0] = (1, -2, -900)
        changed = diagnostics(*groups)["leave_one_triple_out"]["mappings"]
        self.assertEqual(changed[0], fold["mappings"][0])
        self.assertNotEqual(changed[2], fold["mappings"][2])

    def test_history_applied_without_admission(self):
        training = [block((-1, -1, 50), (-1, -1, -10))]
        rules = {"1": cap.gate.empirical(training), "2": cap.gate.empirical([])}
        result = cap.diagnostics([block((-1, -1, 200))]*2, rules)["historical_direct"]
        self.assertEqual(result["by_chain"]["1"]["regret_pp"], 0)
        self.assertEqual(result["by_chain"]["2"]["regret_pp"], 2)
        self.assertEqual(result["regret_pp"], 1)
        with self.assertRaises(ValueError):
            diagnostics(block((1, 2, 3)), block((1, 2, 3), (1, 2, 4)))

    def test_archive_guards_before_scoring(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(cap.check_memory_forks, "verify") as audit:
            root = Path(tmp).resolve()
            base = root/cap.audit.STUDY
            for directory in (base, base/"forks"):
                (directory/"calls").mkdir(parents=True)
                (directory/"dispatch.json").write_bytes(b"{}")
                cap.run.save(directory/"locked.json", {})
                with self.assertRaisesRegex(ValueError, "Receipt seal"):
                    cap.build(root)
                (directory/"locked.json").write_text(json.dumps(cap.run.receipts.fingerprint(directory)),
                                                     encoding="utf8")
            (base/"transfer.json").write_bytes(b"{}")
            cap.run.save(base/"results.json", dict(transfer="wrong"))
            with self.assertRaisesRegex(ValueError, "Unevaluated transfer"):
                cap.build(root)
            audit.assert_not_called()

    def test_full_archive(self):
        from tests.rsi.test_check_memory_forks import archive

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            archive(root)
            result = cap.evaluate(root, write=True)
            for label in cap.LABELS:
                report = result[label]
                self.assertEqual(report["triples"], 50)
                self.assertEqual(report["comparisons"], 4500)
                self.assertEqual(sum(v["n"] for v in report["cells"].values()), 4500)
                self.assertEqual(len(report["historical_direct"]["by_chain"]), 6)
                self.assertEqual(len(report["leave_one_triple_out"]["mappings"]), 50)
                self.assertEqual(set(report["realized_g5"]), set(cap.run.dm.ALL))
            self.assertNotEqual(result["graded"]["cells"], result["strict"]["cells"])
            with patch.object(cap, "build", return_value=result):
                self.assertEqual(result, cap.evaluate(root))
                output = root/cap.audit.STUDY/"capacity.json"
                output.write_bytes(b"{}")
                with self.assertRaisesRegex(ValueError, "Capacity"):
                    cap.evaluate(root, write=True)
                self.assertEqual(output.read_bytes(), b"{}")


if __name__ == "__main__":
    unittest.main()
