from datetime import datetime,timedelta,timezone
import json
import unittest
from unittest.mock import patch

import frame as f


def record(i=1,year=2023,**changes):
    obj=dict(id=str(i),pmid=str(i),pmcid=f"PMC{i}",source="MED",pubType="Review; Journal Article",
             firstPublicationDate=f"{year}-06-01",title=f"Example {i}",doi=f"10.1000/Example.{i}",
             journalTitle="First",journalIssn="0028-0836")
    obj.update(changes)
    return obj


def page(*records):
    return dict(request=dict(queryString=f.c.QUERY.format(2023),resultType="LITE",
                             pageSize=1000,cursorMark="*"),hitCount=len(records),
                resultList=dict(result=list(records)))


def projected(i,year=2023,**changes):
    return dict(f.old.project(record(i,year,**changes),f.date(year,1,1),f.date(year,12,31)),year=year)


def eventlog():
    start=datetime(2020,1,1,tzinfo=timezone.utc)
    records=[dict(event="plan",digest="123"),dict(event="start",slot="x",attempt=1),
             dict(event="failed",slot="x",attempt=1,http=502),
             dict(event="start",slot="x",attempt=2),
             dict(event="received",slot="x",attempt=2,bytes=50,sha256="0"*64),
             dict(event="complete")]
    return [dict(z,index=i,utc=(start+timedelta(seconds=i)).isoformat()) for i,z in enumerate(records)]


def stream(rows):
    return f.events(b"".join(map(f.pack,rows)),"123")


class Frame(unittest.TestCase):
    def test_projection(self):
        obj=f.parse(f.pack(page(record(authorString="private",abstractText="sensitive"))),2023,1,0,"*")
        self.assertIsNone(obj["next"])
        data=json.dumps(obj)
        self.assertFalse(any(k in data for k in ("Example","First","private","sensitive")))
        self.assertEqual(obj["records"][0]["serials"],["00280836"])

    def test_query_and_page_count(self):
        for k,v in (("resultType","core"),("queryString",""),("cursorMark","x"),("pageSize",1)):
            obj=page(record())
            obj["request"][k]=v
            with self.assertRaises(ValueError):
                f.parse(f.pack(obj),2023,1,0,"*")
        with self.assertRaises(ValueError):
            f.parse(f.pack(page(record())),2023,2,0,"*")

    def test_no_repeated_cursors(self):
        obj=page(record())
        obj["hitCount"]=2
        obj["request"]["pageSize"]=1
        with patch.object(f,"WIDTH",1):
            for after in (None,"","*",100):
                obj["nextCursorMark"]=after
                with self.assertRaises(ValueError):
                    f.parse(f.pack(obj),2023,2,0,"*")
            obj["nextCursorMark"]="ab+3=="
            self.assertEqual(f.parse(f.pack(obj),2023,2,0,"*")["next"],"ab+3==")

    def test_wrong_source_and_year(self):
        for obj in (record(pmid="2"),record(source="PPR"),record(year=2024)):
            with self.assertRaises(ValueError):
                f.parse(f.pack(page(obj)),2023,1,0,"*")

    def test_all_aliases_count(self):
        for key in f.FIELDS:
            a,b=projected(1),projected(2)
            b[key]=a[key]
            pool,out=f.summarize([a],[b])
            self.assertFalse(pool)
            z=out["by_year"]["2023"]
            self.assertEqual(z["prior_aliases"],{key:1})
            self.assertEqual(z["flow"]["earlier"],1)

    def test_unicode_doi(self):
        for change in (dict(title="ＥＸＡＭＰＬＥ, 1."),dict(doi="https://doi.org/10.1000/EXAMPLE.1")):
            self.assertFalse(f.summarize([projected(1)],[projected(2,**change)])[0])

    def test_marginal_and_ordered_counts(self):
        a=projected(1)
        b=projected(2,2025,pmcid="PMC1")
        c=projected(3,journalIssn="0028-083X")
        d=projected(4,pubType="Article")
        pool,out=f.summarize([a,b,c,d,projected(5)],[a,c])
        self.assertEqual(len(pool),1)
        z=out["by_year"]["2023"]
        self.assertEqual(z["flow"],dict(duplicate=1,incomplete=2,earlier=0,retained=1))
        self.assertEqual(z["any_prior"],2)
        self.assertEqual(out["by_year"]["2025"]["flow"]["duplicate"],1)

    def test_components_cross_frames(self):
        old=projected(3,2022,journalIssn="0028-0836;0036-8075")
        x=projected(1,journalTitle="alpha")
        y=projected(2,2025,journalTitle="beta",journalIssn="0036-8075")
        self.assertEqual(f.summarize([x,y],[])[1]["components"],2)
        self.assertEqual(f.summarize([x,y],[old])[1]["components"],1)

    def test_attempts(self):
        events=stream(eventlog())
        self.assertEqual(f.receive(events,"x")["bytes"],50)
        self.assertIsNone(next(events,None))
        for i,change in ((0,dict(digest="456")),(2,dict(http=429)),(3,dict(slot="y")),
                         (3,dict(utc=eventlog()[1]["utc"])),(4,dict(attempt=1)),
                         (4,dict(bytes=0)),(5,dict(index=7))):
            seq=eventlog()
            seq[i].update(change)
            with self.assertRaises(ValueError):
                f.receive(stream(seq),"x")

    def test_empty(self):
        self.assertEqual(f.summarize([],[])[0],[])
        with patch.object(f,"counts",return_value={2023:0,2024:2000,2025:1}):
            self.assertEqual(list(f.pages()),[(2024,0,2000),(2024,1,2000),(2025,0,1)])
