"""Check the seven-year screen on fabricated public metadata fields only."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import enroll
import screen_venues as sc

from records import key, digest


def paper(pid,y,**changes):
    result = dict(id=str(pid),title=key("title"+str(pid)),protein=True,
                  year=y,manual=True,complete=True,journal=key("low"),
                  doi=[key("d"+str(pid))],words=4,
                  topics=[[k,1,0,1,0,2,1,0,0] for k in sorted([key("x"),key("y")])])
    result.update(changes)
    return result


def fabricate(base, table):
    save = lambda p,data: enroll.source.save(p,enroll.source.encoded(data))
    for sub in ("inputs","receipts"):
        (base/sub).mkdir()
    events = []
    for y,rows in table.items():
        ids = [r["id"] for r in rows]
        save(base/f"{y}-ids.json",ids)
        for m in range(13):
            path = base/f"{y}-{m:02d}.json"
            period = str(y)
            if m:
                end = enroll.calendar.monthrange(y,m)[1]
                period = f"{y}/{m:02d}/01:{y}/{m:02d}/{end}"
            part = ids if m==3 else []
            save(path,dict(period=period,total=len(part) if m else len(ids),ids=part))
            token = sc.identity("esearch",dict(retmode="json",term=enroll.source.QUERY.format(period=period),
                                               retmax=9999 if m else 0))
            events.append(dict(at="2025-01-01T00:00:00+00:00", endpoint="esearch",
                               request=token,projected=digest(path.read_bytes())))
    for y,rows in table.items():
        file = f"{y}-0000.json"
        save(base/"inputs"/file, rows)
        receipt = base/"receipts"/file
        save(receipt,dict(inputs=digest((base/"inputs"/file).read_bytes()),projected=key(file)))
        save(base/f"{y}-pages.json",{file:digest(receipt.read_bytes())})
        stamp = sc.identity("efetch",dict(id=",".join(r["id"] for r in rows),retmode="xml"))
        events.append(dict(at="2025-01-01T01:00:00+00:00",endpoint="efetch",request=stamp,
                           projected=key(file)))
    (base/"metadata.jsonl").write_bytes(b"".join(map(enroll.source.encoded,events)))
    save(base/"previous.json",{})


class Coverage(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = self.base = Path(temp.name)
        table = {year:[paper(year,year)] for year in sc.YEARS}
        table[2010] += [paper(i,2010) for i in range(3000,3010)]
        table[2018] += [paper(3000,2018,manual=False),
                        paper(4000,2018,complete=False,title=key("title3001")),
                        paper(4001,2018,doi=sorted([key("d3002"),key("extra")]))]
        table[2010][-4]["journal"] = key("excluded")
        table[2010][-3]["protein"] = False
        table[2010][-2]["year"] = 2013
        prior = ({"3003"},{bytes.fromhex(key("title3004"))},{key("d3005")},
                 {key("excluded")},{key("low")})
        fabricate(base,table)
        for p in (patch.object(sc,"PRIVATE",base),patch.object(enroll,"PRIVATE",base),
                  patch.object(enroll,"prior",return_value=({},prior)),
                  patch.object(enroll.source,"fetch",side_effect=AssertionError)):
            p.start()
            self.addCleanup(p.stop)

    def test_full_exclusions(self):
        result = sc.survey()
        self.assertEqual(result["train"],8)
        self.assertFalse(result["eligible"])
        self.assertEqual(result["capacity"][1]["fresh"],0)
        rows = enroll.source.read(self.base/"2010-eligible.json")
        self.assertEqual([r["id"] for r in rows],["2010","3009"])
        self.assertEqual(result["receipts"]["requests"],98)
        self.assertFalse((self.base/"sealed").exists())

    def test_retry_must_match(self):
        path = self.base/"metadata.jsonl"
        first = enroll.json.loads(path.read_bytes().splitlines()[0])
        before = path.read_bytes()
        first.update(error="HTTPError")
        path.write_bytes(enroll.source.encoded(first)+before)
        self.assertEqual(sc.verify_receipts(self.base)["failures"],1)
        first["request"] = "0"*64
        path.write_bytes(enroll.source.encoded(first)+before)
        with self.assertRaisesRegex(ValueError,"unmatched failed requests"):
            sc.verify_receipts(self.base)

    def test_interrupted_read_requires_exact_success(self):
        path = self.base/"metadata.jsonl"
        records = path.read_bytes().splitlines(keepends=True)
        last = enroll.json.loads(records[-1])
        pending = {k:last[k] for k in ("at","endpoint","request")}
        pending["attempt"] = 1
        prefix = b"".join(records[:-1])+enroll.source.encoded(pending)
        path.write_bytes(prefix)
        with self.assertRaisesRegex(ValueError,"unmatched failed requests"):
            sc.verify_receipts(self.base)
        path.write_bytes(prefix+records[-1])
        report = sc.verify_receipts(self.base)
        self.assertEqual(report["failures"],1)
        self.assertEqual(report["reasons"],{"efetch-interrupted":1})

    def test_lost_log_entry(self):
        path = self.base/"metadata.jsonl"
        path.write_bytes(b"".join(path.read_bytes().splitlines(keepends=True)[:-1]))
        with self.assertRaisesRegex(ValueError,"batch binding"):
            sc.survey()

    def test_changed_projection(self):
        path = self.base/"inputs"/"2017-0000.json"
        path.write_bytes(path.read_bytes()+b" ")
        with self.assertRaisesRegex(ValueError,"checksum"):
            sc.survey()


if __name__ == "__main__":
    unittest.main()
