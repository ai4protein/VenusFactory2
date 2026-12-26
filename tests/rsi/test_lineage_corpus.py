"""Synthetic identity, cache and transport tests. No model or ranking calls."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from scripts.evidence_lab import lineage_corpus as c, lineage_corpus_history as h
from scripts.evidence_lab import lineage_corpus_fetch as f


def paper(pid, text=None, year=None):
    obj=dict(id=str(pid),source="MED",title=text if text is not None else f"title {pid}")
    if year:
        obj.update(firstPublicationDate=f"{year}-04-03",isOpenAccess="Y",hasReferences="Y")
    return obj


def fixture(n=7, width=32):
    docs,refs,picks={},{},{}
    for y,offset in zip(c.YEARS,(10000,20000)):
        docs[y]=[paper(offset+i,f"Protein review {offset+i}",y) for i in range(n)]
        picks[y]=[r["id"] for r in docs[y]]
        refs[y]={s:[paper(int(s)*100+j) for j in range(width)] for s in picks[y]}
    return docs,picks,refs


class Inventory(unittest.TestCase):
    def test_selection(self):
        rows=[paper(1,"Protein α","2021"),paper(2,"ＰＲＯＴＥＩＮ_α","2021"),
              paper(3,"Proteins and β","2021"),paper(4,"Protein γ","2021"),
              paper(5,"Protein","2021"),paper(6,"Protein δ","2021"),paper(7,"Protein ε","2021"),
              paper(8,"Antiprotein","2021"),paper(9,"Protein ζ","2020")]
        plan=c.plan("2021",rows,({"4"},{h.title_hash("protein")}),
                    ({"6"},{h.title_hash("protein ε")}))
        self.assertEqual((plan["eligible"],plan["unique"]),(3,2))
        self.assertEqual(plan,c.plan("2021",rows[::-1],({"4"},{h.title_hash("protein")}),
                          ({"6"},{h.title_hash("protein ε")})))
        with self.assertRaisesRegex(ValueError,"duplicate"):
            c.plan("2021",rows+rows[:1],(set(),set()),(set(),set()))

    def test_collisions(self):
        docs,picks,refs=fixture(width=40)
        a,b=c.YEARS
        ids=picks[a]
        first=refs[a][ids[0]]
        refs[b][picks[b][0]] += [paper(ids[-1],""),paper(first[1]["id"],""),
                                 paper("","title "+first[2]["id"])]
        refs[a][ids[1]] += [paper(first[3]["id"],""),paper(10,first[4]["title"])]
        first += [paper(first[5]["id"],"conflict"),first[6],paper(ids[1])]
        meta,parts=c.both(c.YEARS,docs,picks,refs,({first[7]["id"]},{h.title_hash(first[8]["title"])}))
        self.assertEqual(meta[a]["topics"],1)
        self.assertEqual(meta[a]["removed_reviews"]["cross_year"],1)
        self.assertEqual(meta[b]["removed_reviews"]["remainder"],1)
        self.assertEqual(len(parts[a][2]),6*40-7)
        # Both conflict and identical repetition are also duplicate occurrences.
        self.assertEqual(meta[a]["removed_references"]["repeated"],2)
        self.assertEqual(len(parts[a][0][0][1]),9)
        self.assertFalse(meta[b]["sufficient"])

    def test_insufficient(self):
        d,s,r=fixture(6,29)
        self.assertEqual(c.both(c.YEARS,d,s,r,(set(),set()))[0]["2021"]["topics"],0)
        with self.assertRaisesRegex(TypeError,"boolean"):
            c.build(None,score=1)


class Retrieval(unittest.TestCase):
    def cache(self):
        tmp=TemporaryDirectory(dir=h.ROOT if h.ROOT.is_dir() else None)
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        (root/"public").mkdir()
        result=f.Cache(root,"L",online=True)
        result.next=0
        return result

    def test_fetch(self):
        cache=self.cache()
        with patch.object(f,"get",return_value=h.canonical(dict(hitCount=1,
                resultList=dict(result=[dict(paper(1,"Protein","2021"),extra="x")])))):
            self.assertEqual(cache.collect("2021"),[paper(1,"Protein","2021")])
        replay=f.Cache(cache.store.parent,"L")
        self.assertEqual(replay.collect("2021"),[paper(1,"Protein","2021")])
        with self.assertRaisesRegex(ValueError,"duplicate"):
            replay.collect("2021")
        with self.assertRaisesRegex(ValueError,"lock"):
            f.Cache(cache.store.parent,"other")
        (cache.store/"2021"/"search-1.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError,"digest"):
            f.Cache(cache.store.parent,"L").collect("2021")

    def test_errors(self):
        for n,delay in enumerate([6,12,24,None],1):
            self.assertEqual(f.transient(TimeoutError(),n),delay)
        for status in [302,401,403,404]:
            with HTTPError("unused",status,"",{},None) as exc:
                self.assertIsNone(f.transient(exc,1))
        with HTTPError("unused",429,"",{"Retry-After":"56"},None) as exc:
            self.assertEqual(f.transient(exc,1),56)
        cache=self.cache()
        with patch.object(f,"get",return_value=b"not json") as get:
            with self.assertRaisesRegex(ValueError,"terminal"):
                cache.collect("2021")
            get.assert_called_once()
        with self.assertRaisesRegex(ValueError,"terminal"):
            f.Cache(cache.store.parent,"L")

    def test_guard(self):
        cache=self.cache()
        with self.assertRaisesRegex(ValueError,"unfrozen"):
            cache.collect("2020","1")
        with self.assertRaisesRegex(ValueError,"reference"):
            f.url("2020","1/2",1,"*")
        cache=self.cache()
        with patch.object(f,"get",return_value=h.canonical(dict(hitCount=2,
                resultList=dict(result=[paper(1)]),nextCursorMark="*"))):
            with self.assertRaisesRegex(ValueError,"repeated"):
                cache.collect("2020")


if __name__=="__main__":
    unittest.main()
