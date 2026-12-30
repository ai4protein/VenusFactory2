from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import extend_records as e


class ExtendedRetrieval(unittest.TestCase):
    def test_choice_precedes_scores(self):
        d = e.fingerprint()
        self.assertEqual(e.GRID[:84], tuple(range(660, 993, 4)))
        self.assertEqual(d["total"], 7_560_000)
        self.assertEqual((min(e.ADDED), max(e.ADDED)), (661, 994))
        self.assertTrue(set(e.GRID).isdisjoint(e.first.c.PILOT))
        self.assertEqual(set(map(lambda i: i % 4, e.GRID)), {0, 1, 2})
        for missing in (e.ADDED[:-1], e.ADDED[::-1], e.ADDED[:-1]+(660,)):
            with patch.object(e, "ADDED", missing), self.assertRaises(ValueError):
                e.fingerprint()

    def test_explicit_cache(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()/"archive"
            with patch.dict(e.os.environ, VF2_AUDIT_AUX=str(root)):
                self.assertEqual(e.folder(), root)
                self.assertFalse(root.exists())
        for value in ("", "local", str(e.ROOT/"data"), str(e.first.PRIVATE)):
            with patch.dict(e.os.environ, VF2_AUDIT_AUX=value), self.assertRaises(ValueError):
                e.folder()

    def test_slots_do_not_restart(self):
        pages = [dict(part=k, summary=dict(records=30_000)) for k in (660, 661)]
        with patch.object(e, "GRID", (660, 661)), patch.object(e, "recover", return_value=range(30_000)):
            data = list(e.scan(pages))
            self.assertEqual((data[29999], data[30000], data[-1]), ((29999, 29999), (30000, 0), (59999, 29999)))
            with self.assertRaises(ValueError):
                list(e.scan(pages[::-1]))

    def test_source_collision(self):
        repeated = [dict(part=p, source="same", summary=dict(records=30000, bytes=30, by_year={"2013": 2},
                    flow={"projected": 2, "other": 29998})) for p in e.GRID]
        with self.assertRaises(ValueError):
            e.aggregate(repeated)
        with self.assertRaises(ValueError):
            e.aggregate(repeated[:84])
        with self.assertRaises(ValueError):
            e.recover({"part": 703})


if __name__ == "__main__":
    unittest.main()
