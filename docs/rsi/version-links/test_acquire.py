"""Synthetic checks of bibliographic requests and projections."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import acquire as a
import reader as r


def med_record():
    return dict(id="42",pmid="42",source="MED",pubYear="2019",firstPublicationDate="2019-03-01",
                journalInfo={"journal":{"nlmid":"123","title":"Example"}},
                title="The Protein!",abstractText="do not retain",authorString="secret",
                doi="HTTPS://doi.org/10.123/ABC",
                commentCorrectionList={"commentCorrection":[dict(type="Preprint in",source="PPR",id="PPR7")]})


class Metadata(unittest.TestCase):
    def test_no_readable_text(self):
        x = a.project(med_record(),"MED")
        self.assertTrue(x["literal"])
        self.assertEqual(x["title"],r.digest("the protein"))
        self.assertEqual(x["venue"],r.digest("123"))
        self.assertEqual(x["doi"],r.digest("10.123/abc"))
        self.assertEqual(x["links"],["PPR7"])
        for name in ("Example","Protein","secret","do not retain"):
            self.assertNotIn(name,json.dumps(x))

    def test_sources_and_duplicates(self):
        for row in (dict(med_record(),pmid="3"),dict(med_record(),source="PPR")):
            with self.assertRaises(ValueError):
                a.project(row,"MED")
        data = dict(hitCount=2,resultList=dict(result=[med_record(),med_record()]))
        with self.assertRaises(ValueError):
            a.extract(data,"MED")

    def test_ambiguous_links(self):
        row = med_record()
        row["commentCorrectionList"]["commentCorrection"][0]["source"]="MED"
        info = a.project(row,"MED")
        self.assertTrue(info["ambiguous"])
        self.assertFalse(info["links"])

    def test_ppr_family(self):
        v = dict(id="PPR7",source="PPR",versionList=dict(version=[dict(source="PPR",id="PPR1")]))
        self.assertEqual(a.project(v,"PPR")["family"],["PPR1","PPR7"])
        with self.assertRaises(ValueError):
            a.project(dict(v,id="42"),"PPR")

    def test_stale_year_and_cursor(self):
        row = a.project(med_record(),"MED")
        with patch.object(a,"PAGE",1), patch.object(a,"request",return_value=dict(size=2,rows=[row],cursor="*")):
            for year in (2019,2020,2024):
                with self.assertRaises(ValueError):
                    a.med(year,False)

    def test_missing_only_and_foreign_id(self):
        def result(key):
            return dict(size=1,rows=[dict(number=key)])
        with patch.object(a,"request",side_effect=[result("PPR1"),result("PPR2")]) as call:
            self.assertEqual(set(a.preprints({"PPR1","PPR2"},False)),{"PPR1","PPR2"})
            self.assertNotIn("PPR1",call.call_args.args[2])
        with patch.object(a,"request",return_value=result("PPR9")):
            with self.assertRaises(ValueError):
                a.preprints({"PPR1"},False)

    def test_cache_mutation(self):
        with TemporaryDirectory() as name:
            folder = Path(name)
            url = r.address("X","idlist",1)
            key = dict(name="sample",attempt=1,request=r.digest(url))
            with self.assertRaises(ValueError):
                r.request(folder,"sample",url,None,False)
            path = folder/"sample.json"
            r.save(path,{"n":1})
            r.append(folder/"attempts.jsonl",dict(key,stage="start"))
            with self.assertRaises(ValueError):
                r.request(folder,"sample",url,None,False)
            r.append(folder/"attempts.jsonl",dict(key,stage="ok",projection=r.digest(path.read_bytes())))
            self.assertEqual(r.request(folder,"sample",url,None,False),{"n":1})
            path.write_bytes(b"{}")
            with self.assertRaises(ValueError):
                r.request(folder,"sample",url,None,False)
            with self.assertRaises(ValueError):
                r.request(folder,"sample",url+"x",None,False)
