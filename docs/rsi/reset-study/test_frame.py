from http.client import IncompleteRead
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import frame as f


class Frame(TestCase):
    def test_frozen_bounds(self):
        f.lock()
        self.assertEqual(f.period(1992,2),"1992/02/01:1992/02/29")
        self.assertEqual(f.period(2007,0),"2007")
        self.assertEqual(f.MIN_PAPERS,16036)
        for y in [1989,2008]:
            with self.assertRaises(ValueError):
                f.period(y,1)

    def test_monthly_union(self):
        with TemporaryDirectory() as folder:
            d = Path(folder)
            for m in range(13):
                row = dict(period=f.period(1992,m),total=1 if m else 2,ids=["11"] if m else [])
                f.source.save(d/f"1992-{m:02d}.json",f.source.encoded(row))
            with self.assertRaisesRegex(ValueError,"union"):
                f.annual(d,1992)
            path = d/"1992-01.json"
            path.write_bytes(f.source.encoded(dict(period=f.period(1992,1),total=1,ids=["2"])))
            self.assertEqual(f.annual(d,1992),["2","11"])
            path.write_bytes(f.source.encoded(dict(period=f.period(1992,1),total=2,ids=["2","2"])))
            with self.assertRaisesRegex(ValueError,"incomplete"):
                f.annual(d,1992)

    def test_every_interruption_logged(self):
        with TemporaryDirectory() as folder, patch.object(f,"sleep"), patch.object(f,"urlopen") as delivery:
            delivery.side_effect = IncompleteRead(b"",100)
            d = Path(folder)
            with self.assertRaises(IncompleteRead):
                f.monthly(d,1999,0,True)
            attempts = [json.loads(r) for r in (d/"metadata.jsonl").read_bytes().splitlines()]
            self.assertEqual([x["attempt"] for x in attempts],[1,2,3,4])
            self.assertEqual({x["error"] for x in attempts},{"IncompleteRead"})
            self.assertEqual(len({x["request"] for x in attempts}),1)
            self.assertFalse((d/"1999-00.json").exists())
