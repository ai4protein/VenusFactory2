from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import place_reviews as r


class SeparateSeeds(unittest.TestCase):
    def test_exact(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t).resolve()
            with patch.object(r,"DRAWS",d):
                raw=bytes(range(32))
                r.seed_file("support").write_bytes(raw)
                self.assertEqual(r.seed("support",r.sha(raw)),raw)
                with self.assertRaises(ValueError):
                    r.seed("support","b"*64)
                with self.assertRaises(ValueError):
                    r.seed_file("../")
                with self.assertRaises(ValueError):
                    r.seed_file("held")
                r.seed_file("endpoint").write_bytes(raw[:-1])
                with self.assertRaises(ValueError):
                    r.seed("endpoint",r.sha(raw[:-1]))

    def test_locks(self):
        self.assertNotEqual(r.seed_file("endpoint"),r.seed_file("support"))
        self.assertEqual(r.method()["earlier"],r.EARLIER)
