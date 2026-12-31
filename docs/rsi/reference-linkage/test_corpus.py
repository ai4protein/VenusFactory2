import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import zlib

import corpus as c
from test_admission import paper
from test_reading import sample,review


class ArticleArchive(unittest.TestCase):
    def test_order(self):
        rows=[paper(i) for i in range(10,110)]
        self.assertEqual(c.ordered(rows),c.ordered(rows[::-1]))
        for field in ("i","c","t","d","ascii"):
            with self.assertRaises(ValueError):
                c.ordered([rows[0],rows[1]|{field:rows[0][field]}])

    def test_compressed(self):
        data=c.pack(dict(example=[1,2,3]))
        raw=zlib.compress(data)
        self.assertEqual(c.unpack(raw,len(data),c.sha(data))["example"],[1,2,3])
        for buf,n,dig in ((raw,len(data)-1,c.sha(data)),(raw,len(data),"a"*64),
                          (raw+raw,len(data),c.sha(data)),(raw[:-1],len(data),c.sha(data))):
            with self.assertRaises(ValueError):
                c.unpack(buf,n,dig)

    def test_store(self):
        with tempfile.TemporaryDirectory() as root:
            folder=Path(root).resolve()
            with patch.object(c,"IDENTITIES",folder),patch.object(c,"WORDS",folder):
                events=c.c.Session(folder/"log",lambda u,l:review(),lambda _:None)
                row=sample()|dict(stratum="classes")
                try:
                    self.assertEqual(c.store(events,0,row),("received","parsed"))
                    with self.assertRaises(ValueError):
                        c.store(events,0,row)
                finally:
                    events.close()
                meta,words=c.paths(0)
                data=c.json.loads(meta.read_bytes())
                c.validate(data,row,"received",c.sha(review()))
                symbols=c.sequences(data)
                self.assertEqual(len(symbols["titles"]),17)
                with self.assertRaises(ValueError):
                    c.validate(data,row|dict(i="11"),"received",c.sha(review()))
                with words.open("ab") as f:
                    f.write(b"x")
                with self.assertRaises(ValueError):
                    c.sequences(data)

    def test_path_bounds(self):
        for value in (True,-1,445,"../"):
            with self.assertRaises(ValueError):
                c.paths(value)
