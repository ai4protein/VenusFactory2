from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import collect as c


def row(n, **kwargs):
    return dict(source="MED", id=str(n), firstPublicationDate="2001-02-03",
                journalTitle="Journal of Testing", title="Item "+str(n)) | kwargs


class Response:
    def __init__(self, status, rows):
        self.code = status
        self.data = c.pack(dict(resultList=dict(result=rows), hitCount=len(rows)))
        self.headers = {"Content-Length":str(len(self.data))}
        self.closed = False

    def open(self, request, timeout):
        self.url = request.full_url
        return self

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.closed = True

    def geturl(self):
        return self.url

    def read(self, limit):
        return self.data[:limit]


class TestCollect(TestCase):
    def test_errors(self):
        for values in ([row(3)], [row(1,pmid="7")], [row(1,source="PMC")], [row(1),row(1)]):
            with self.assertRaises(RuntimeError):
                c.get(["1","2"], 0, lambda x:None, Response(200,values))
        with self.assertRaises(ValueError):
            c.project(c.pack(dict(resultList={"result":[]},hitCount=1)), ["2"])

    def test_retry_and_audit(self):
        log, times = [], []
        r = Response(503, [])
        with self.assertRaises(RuntimeError):
            c.get(["1"], 0, log.append, r, times.append)
        self.assertTrue(r.closed)
        self.assertEqual(times,[2,4,8])
        self.assertEqual(len(log),4)
        self.assertIsNone(log[-1]["retry"])

    def test_no_text_or_doi(self):
        log = []
        out = c.get(["5","6"], 0, log.append,
                    Response(200, [row(5,doi="https://doi.org/10.TEST/Abc")]))
        self.assertEqual(out["5"],(2001, c.hashed("vf-frame-01/journaloftesting"),
                                   c.hashed("item 5"), c.hashed("10.test/abc")))
        self.assertNotIn("10.test",str(log).lower())
        self.assertNotIn("item 5",str(out))

    def test_exclusion_sequence(self):
        batch = list(map(str,range(1,13)))
        rows = [row(1,firstPublicationDate="2001"), row(2,journalTitle=""),
                row(3,title="?"),row(4),row(5,title="Item-4"),row(6,title="Item 7"),
                row(7),row(8,doi="a"),row(9,doi="DOI: A"),row(10),row(11)]
        info, groups = c.allocate(c.get(batch,0,lambda x:None,Response(200,rows)),
                                  batch, {c.paper("Item 4")})
        self.assertEqual(info["kept"],2)
        self.assertEqual(info["missing_doi"],2)
        self.assertEqual(info["excluded"], dict(absent=1, date=1, venue=1, title=1,
                                               prior_title=2, repeated_title=2, repeated_doi=2))
        self.assertEqual(sum(map(len,groups.values())),1)

    def test_grouping(self):
        self.assertEqual([c.partition(f"{d:064x}") for d in range(10)],
                         ["fit"]*2+["development"]*2+["calibration"]*2+["evaluation"]*4)
        self.assertEqual(c.bibliographic(row(1, journalTitle="J. a"))[1],
                         c.bibliographic(row(1, journalTitle="J-A"))[1])
        self.assertIsNone(c.bibliographic(row(1, firstPublicationDate="2001-02-29"))[0])

    def test_resume(self):
        with TemporaryDirectory() as temp, patch("collect.build_opener") as source, \
                patch("collect.time.sleep"):
            source.return_value = Response(200,[row(5)])
            expected = c.collect(["5","6"], lambda _:None, Path(temp))
            source.return_value = None
            self.assertEqual(c.collect(["5","6"],lambda _:None,Path(temp)),expected)
            with self.assertRaises(ValueError):
                c.collect(["6","5"],lambda _:None,Path(temp))
