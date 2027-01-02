"""Keep the canceled transfer distinct from the offline negative control."""
import hashlib
import json
from pathlib import Path
import unittest


HERE = Path(__file__).resolve().parent


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


class StoppedTransfer(unittest.TestCase):
    def setUp(self):
        file = HERE/"stop.json"
        self.assertEqual(digest(file), "e9c69b7b53d8302cb609340fe6c46efe3907b55cd7ce0bcdcee89d6bd6aa62d1")
        self.stop = json.loads(file.read_bytes())

    def test_source_disposition(self):
        r = self.stop
        self.assertEqual(r["source"], "8b653a09abef4ab327752c60fd205c97960c49268b980189d928d6d897201f73")
        self.assertFalse(r["independent_replay"])
        self.assertEqual(r["source_scheduled"], r["source_failed_reservations"] + r["source_unreserved"])
        self.assertEqual([r[k] for k in ("source_failed_reservations", "source_launched",
                                         "source_unreserved")], [3, 0, 150])

    def test_no_empirical_result(self):
        r = self.stop
        self.assertEqual(r["status"], "stopped before empirical acquisition")
        self.assertEqual([r[k] for k in ("empirical_archives", "additional_requests",
                                         "transferred_rules", "scored")], [0, 0, 0, 0])
        methods = ["SAMPLE.md", "ANALYSIS.md", "acquire.py", "policies.py"]
        self.assertEqual(r["methods"], {k: digest(HERE/k) for k in methods})
