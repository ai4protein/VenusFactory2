from datetime import date
import unittest
import lag_collect as lc


class Collection(unittest.TestCase):
    def test_project(self):
        row = {"source":"MED","id":"1","pmid":"1","title":"Protein records","pubYear":"2022",
               "firstPublicationDate":"2022-01-01","firstIndexDate":"2021-12-31","abstractText":"omit"}
        result = {"hitCount":1,"resultList":{"result":[row]}}
        item, = lc.extract(result)
        self.assertNotIn("tokens", item)
        self.assertNotIn("Protein", str(item))
        self.assertNotIn("omit", str(item))
        self.assertEqual((item["electronic"], item["indexed"]), ("","2021-12-31"))
        row["firstIndexDate"] = "2022-01-32"
        with self.assertRaises(ValueError):
            lc.extract(result)

    def test_bisect(self):
        start, end = date(2022,1,1), date(2022,1,2)

        def exercise(broken):
            values = iter([list(range(600)), list(range(300)), list(range(300-broken, 600-broken))])
            def read(*_):
                data = next(values)
                return {"size":len(data), "rows":list(map(str,data))}
            bins = []
            self.assertEqual(len(lc.scan(start,end,read,bins)),600)
            self.assertEqual([b[:2] for b in bins],[(start,start),(end,end)])
        exercise(0)
        with self.assertRaises(ValueError):
            exercise(1)
        with self.assertRaises(ValueError):
            lc.scan(start,start,lambda *_: dict(size=1001,rows=[]),[])

    def test_complete_day(self):
        keys = list(map(str, range(1,1243)))
        day = date(2022,1,1)
        def split(name, *_):
            if name.startswith("ids"):
                return dict(size=1242, rows=keys[:1000])
            group = keys[:400] if name.endswith("-a") else keys[400:]
            return dict(size=len(group), rows=group)
        bins = []
        self.assertEqual(lc.scan(day, day, split, bins),set(keys))
        self.assertEqual(bins[0][2],tuple(keys))
        with self.assertRaises(ValueError):
            lc.overfull(day, split, 1242, {"other"})

    def test_drift(self):
        start = date(2022,2,2)
        ids = ("1","2")
        def read(*_):
            return [dict(number=i,date=str(start)) for i in ids]
        self.assertEqual(lc.read_bin(start,start,ids,read),read())
        with self.assertRaises(ValueError):
            lc.read_bin(start,start,("1","3"),read)
        with self.assertRaises(ValueError):
            lc.read_bin(start+lc.ONE,start+lc.ONE,ids,read)
        big = tuple(map(str,range(1,520)))
        def exact(name, *args):
            pos = int(name.split("-")[-1])
            return [dict(number=i,date=str(start)) for i in big[pos:pos+80]]
        self.assertEqual(len(lc.read_bin(start,start,big,exact)),len(big))
