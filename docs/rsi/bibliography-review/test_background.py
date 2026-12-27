from pathlib import Path
from datetime import datetime, timezone, timedelta
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

import background as g


def document(k):
    return dict(pmid=k, pubYear=2011, title="  A Test!", doi="DOI: 10.00/A",
                authors="not an input", citedPmids=[2,3], citedByPmids=[4,5])


class Graph(unittest.TestCase):
    def test_orientation(self):
        row = document(1)
        x = g.projection(row,2011)
        self.assertEqual(x["links"],[2,3])
        self.assertEqual(x["title"], g.digest(b"a test"))
        self.assertEqual(x["doi"],g.digest(b"10.00/a"))
        self.assertEqual(set(x),g.FIELDS)
        self.assertNotIn(b"Test",g.wire(x))
        self.assertEqual(g.projection(dict(row,citedByPmids=[7,8]),2011),x)

    def test_unavailable(self):
        row = document(1)
        for edit, wanted in ((dict(title=""),"missing_title"), (dict(citedPmids=[]),"covered"),
                             (dict(citedPmids=None),"unknown_links"),(dict(doi=None),"covered"),
                             (dict(pubYear=2013),"different_year"),(dict(pubYear=None),"unknown_year")):
            self.assertEqual(g.projection(dict(row,**edit),2011)["status"], wanted)

    def test_duplicate_and_self(self):
        x = g.projection(dict(document(3),citedPmids=[5,3,7,5,3]),2011)
        self.assertTrue(x["self_link"])
        self.assertEqual(x["links"], [5,7])
        self.assertEqual(x["duplicates"], 2)

    def test_corruption(self):
        for edit in (dict(doi=[]),dict(pubYear="2011"),dict(pmid=True),
                     dict(citedPmids=[True]),dict(citedPmids=["3"])):
            with self.assertRaises(ValueError):
                g.projection(dict(document(1),**edit),2011)
        for ids in ([],[1,1],[2],[0]):
            raw = g.wire({"data":[document(k) for k in ids]})
            with self.assertRaises(ValueError):
                g.decode(raw,2011,[1])

    def test_missing(self):
        arr = g.decode(g.wire({"data":[document(3)]}),2011,[5,3])
        self.assertEqual(g.validate(arr,2011,[5,3]),1)
        with self.assertRaises(ValueError):
            g.validate(arr,2011,[3,5])

    def test_complete_local_run(self):
        raw = g.wire({"data":[document(3)]})
        with TemporaryDirectory() as folder:
            d = Path(folder)
            cache = d/"cache"
            with patch.multiple(g,CACHE=cache, LOG=cache/"receipts", PUBLIC=d/"result", PRIVATE=d), \
                 patch.object(g,"batches",return_value=[(2011,[2,3])]), \
                 patch.object(g.time,"sleep"), patch.object(g,"datetime",wraps=datetime) as clock, \
                 patch.object(g,"retrieve",side_effect=[OSError(),raw]) as req:
                start = datetime(2026, 1, 1, tzinfo=timezone.utc)
                clock.now.side_effect = [start,start+timedelta(seconds=8)]
                trials = g.collect(True)
                self.assertEqual(trials,g.collect(False))
                self.assertEqual(req.call_count,2)
                self.assertEqual(trials[2][1]["status"],"absent")
                file, = cache.glob("*.json")
                file.write_bytes(file.read_bytes()+b" ")
                with self.assertRaises(ValueError):
                    g.collect(False)


if __name__=="__main__":
    unittest.main()
