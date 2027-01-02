"""Adversarial checks on the stopped preprint study. No client or private inputs."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT/"scripts/rsi/evaluation/audit_transfer.py"
spec = spec_from_file_location("audit_chronological_study", CLI)
audit = module_from_spec(spec)
spec.loader.exec_module(audit)


class InterruptionTests(unittest.TestCase):
    def setUp(self):
        self.stop = audit.read("interruption.json", audit.STOP)
        self.packet = audit.read("packet_g1.lock", self.stop["packet"])
        self.design = audit.read("design.lock", self.stop["design"])

    def test_public_readback(self):
        output = subprocess.check_output([sys.executable, "-B", "-I", "-S", str(CLI)])
        data = json.loads(output)
        self.assertEqual(data["held_out"], {"bioinformatics": 480, "cancer_biology": 480})
        self.assertEqual(data["development_errors"], {"install": 25, "keep": 64, "return": 8})
        self.assertEqual([data[k] for k in ("reserved", "unreserved", "launched", "scored")], [3, 150, 0, 0])
        self.assertEqual(data["unknown_token_totals"], 3)

    def test_dropped_record(self):
        self.stop["rows"].pop()
        self.assertRaises(ValueError, audit.check_attempts, self.stop, self.packet)

    def test_usage_is_missing(self):
        self.stop["rows"][0]["usage"]["total_tokens"] = 0
        with self.assertRaisesRegex(ValueError, "Usage imputed"):
            audit.check_attempts(self.stop, self.packet)

    def test_false_price(self):
        self.stop["charges"]["measured"]["cost_usd"] = 0
        self.assertRaises(ValueError, audit.check_attempts, self.stop, self.packet)

    def test_unissued_and_unscored(self):
        for field in ("scored", "launched", "unreserved", "reserved"):
            altered = {**self.stop, field: 1}
            self.assertRaises(ValueError, audit.check_slots, altered, self.design, self.packet)

    def test_wrong_launch_list_even_with_updated_ledger_digest(self):
        self.stop["events"][1]["started"].append(self.stop["rows"][0]["case"])
        self.stop["ledger"] = sha256(b"".join(map(audit.compact, self.stop["events"]))).hexdigest()
        with self.assertRaisesRegex(ValueError, "Launch record"):
            audit.check_slots(self.stop, self.design, self.packet)

    def test_changed_receipt(self):
        self.stop["rows"][1]["receipt"] = "f"*64
        with self.assertRaisesRegex(ValueError, "projection"):
            audit.check_attempts(self.stop, self.packet)

    def test_changed_failure_time(self):
        self.stop["diagnostics"][2]["finished"] = "2099-01-02T00:00:00+00:00"
        self.assertRaises(ValueError, audit.check_attempts, self.stop, self.packet)

    def test_dropped_future_assignment(self):
        self.design["order"][4][-1].pop()
        self.assertRaises(ValueError, audit.check_slots, self.stop, self.design, self.packet)

    def test_impossible_development_error(self):
        gate = audit.read("admission.json", self.design["admission"])
        parts = audit.read("partitions.json", self.design["partition"])
        allocation = audit.read("eligibility.json", parts["eligibility"])["allocation"]
        gate["counts"][0]["keep_mistake"] = 0
        self.assertRaises(ValueError, audit.check_development, gate, allocation)
