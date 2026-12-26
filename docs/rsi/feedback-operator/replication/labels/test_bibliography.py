from hashlib import sha256
from io import BytesIO
import gzip
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import bibliography as b


def make(ref, code):
    return b"\t".join([b"\xff"]*5+[ref,code]+[b"\xfe"]*10)+b"\n"


def example():
    return gzip.compress(b"!gaf-version: 2.2\n!date-generated: 2026-08-05\n"+b"".join([
        make(b"x:other|PMID:1", b"IDA"),
        make(b"PMID:1", b"IDA"),
        make(b"PMID:1|PMID:1", b"IPI"),
        make(b"PMID:2", b"IEA"),
        make(b"PMID:3|PMID:4", b"IMP"),
        make(b"PMID:05", b"TAS"),
        make(b"PMID:2", b"UNKNOWN"),
        make(b"x:6", b"IMP")]))


def stream(raw):
    return b.stream(BytesIO(raw), time.monotonic()+10)


class Bibliography(unittest.TestCase):
    def test_two_field_projection(self):
        data = example()
        pairs, meta = stream(data)
        self.assertEqual({"1":["IDA","IPI"], "2":["IEA"]}, pairs)
        self.assertEqual(meta["compressed_sha256"], sha256(data).hexdigest())
        self.assertEqual(meta["rows"], 8)
        self.assertEqual(meta["pairs"], 3)
        self.assertEqual(meta["rows_by_status"],
                         dict(usable=4,no_pmid=1,unknown_code=1,ambiguous_pmid=1,malformed_pmid=1))

    def test_bad_input(self):
        for data in [example()[:-2], gzip.compress(b"!gaf-version: 2.2\nshort\n"),
                     gzip.compress(b"!gaf-version: 2.1\n"), gzip.compress(make(b"PMID:1",b"IDA"))]:
            with self.assertRaises((EOFError,ValueError)):
                stream(data)

    def test_history_and_cross_source(self):
        doc = b.aggregate({"a":{"1":["IDA"],"3":["IMP"],"4":["IPI","IDA"]},
                           "b":{"2":["IPI"],"4":["IPI","IEA"],"5":["IEA"]}},
                          {"older":{"1"},"more":{"2"}})
        self.assertEqual(doc["pooled"]["fresh"]["distinct_pmids"],3)
        self.assertEqual(doc["pooled"]["fresh"]["pairs"],5)
        self.assertEqual(doc["pooled"]["fresh"]["by_code"]["IPI"],1)
        self.assertEqual(doc["pooled"]["shared"],1)
        self.assertEqual(doc["pooled"]["exclusive"]["distinct_pmids"],2)
        self.assertEqual(doc["sources"]["a"]["exclusive"]["by_code"]["IMP"],1)
        self.assertEqual(doc["sources"]["a"]["exclusive"]["by_code"]["IDA"],0)
        self.assertEqual(doc["overlap_after_history"]["a"]["b"],1)

    def test_access_denial_and_integrity(self):
        with tempfile.TemporaryDirectory(dir=b.ROOT) as folder:
            root = Path(folder)
            doc = dict(urls={"x":"a","y":"b"})
            b.store(root/"lock.json",dict(plan=b.digest(b.pack(doc)),at=b.at()))
            private = root/"private"
            private.mkdir()
            def send(url,meta):
                if url == "a":
                    raise HTTPError(url,403,"denied",{},None)
                meta.update(status=200)
                return stream(example())

            with patch.multiple(b,ROOT=root,LOG=root/"requests.jsonl",PRIVATE=private,SOURCES=("x","y")):
                b.acquire(doc,send,lambda n:None)
                sources,_ = b.replay(doc)
                self.assertEqual(set(sources),{"y"})
                self.assertEqual(json.loads(b.LOG.read_bytes().splitlines()[1])["status"],403)
                self.assertEqual(len(b.LOG.read_bytes().splitlines()),4)
                with self.assertRaises(ValueError):
                    b.acquire(doc,send,lambda n:None)
                (private/"y.json").write_bytes(b"{}")
                with self.assertRaises(ValueError):
                    b.replay(doc)


if __name__ == "__main__":
    unittest.main()
