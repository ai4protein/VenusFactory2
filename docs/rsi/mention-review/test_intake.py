"""Identity and annotation accounting on private directories containing fictional records."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import acquire as a
import mention_intake as m
import linkage
from test_records import synthetic


class Intake(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        self.items = [synthetic("123", "train", 7, False), synthetic("456", "test", 3),
                      synthetic("987", "test", 1, False)]
        self.archive = a.digest(b"invented archive")
        self.index = m.identity(self.folder, self.items, self.archive, True)
        active = {k: set() for k in linkage.OLD}
        active["revision_transfer"] = self.items[-1].aliases
        query = a.content(self.folder, "identity.local")
        incoming = linkage.intersect(query, active)
        a.write(self.folder, "intersection.local", incoming)
        self.exchange = a.digest(incoming)

    def call(self, create=True):
        return m.allocate(self.folder, self.items, self.archive, self.index, self.exchange, create)

    def test_replay_admission_failure(self):
        record, key = self.call()
        self.assertEqual((record, key), self.call(False))
        self.assertEqual(record["graph"]["retained"], 2)
        self.assertEqual(record["roles"]["targets"], {"nlm": 0, "med": 1})
        self.assertFalse(record["roles"]["admitted"])
        self.assertEqual(len(record["roles"]["failures"]), 5)
        self.assertEqual(key, a.digest(a.content(self.folder, "eligibility.json")))
        self.assertEqual(set(json.loads(a.content(self.folder, "policy.local"))), {"nlm", "med"})
        with self.assertRaises(FileExistsError):
            self.call()

    def test_guard_against_partial_or_altered_submission(self):
        saved = self.exchange
        self.exchange = "f"*64
        with self.assertRaises(ValueError):
            self.call()
        self.exchange = saved
        self.items.pop()
        with self.assertRaises(ValueError):
            self.call()
        with self.assertRaises(ValueError):
            m.protect(a.HERE)
        with self.assertRaises(ValueError):
            m.protect(a.HERE.parents[2])

    def test_changed_secret_only_invalidates_reproduction(self):
        before = self.call()
        self.items[1] = synthetic("456", "test", 9)
        self.assertEqual(self.index, m.identity(self.folder, self.items, self.archive, False))
        with self.assertRaises(ValueError):
            self.call(False)
        self.assertEqual(before[1], a.digest(a.content(self.folder, "eligibility.json")))


if __name__ == "__main__":
    unittest.main()
