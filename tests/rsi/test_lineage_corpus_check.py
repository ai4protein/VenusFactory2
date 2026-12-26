"""Independent audit tests on wholly synthetic bibliographies."""
from copy import deepcopy
from hashlib import sha256
from itertools import chain
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import lineage_corpus_check as audit
from scripts.evidence_lab import lineage_corpus as c, lineage_corpus_history as h
from scripts.evidence_lab import lineage_corpus_publish as package


def row(identifier, year="", title=None):
    d = dict(id=str(identifier), source="MED", title=f"record {identifier}" if title is None else title)
    if year:
        d.update(firstPublicationDate=f"{year}-02-02",isOpenAccess="Y",hasReferences="Y")
        d["title"] = f"Proteins {identifier}" if title is None else title
    return d


def trial(count, width):
    docs, refs = {}, {}
    for year, start in zip(audit.YEARS, (3000, 5000)):
        docs[year] = [row(start+i, year) for i in range(count)]
        refs[year] = {r["id"]:[row(100*int(r["id"])+j) for j in range(width)] for r in docs[year]}
    return docs, refs


EMPTY = (set(), set())


class Reconstruction(unittest.TestCase):
    def test_agreement_and_overlap(self):
        docs, refs = trial(12, 33)
        y, other = audit.YEARS
        d = docs[y]
        d[0]["title"] = "Protein ① Unicode"
        d[1]["title"] = "PROTEIN_1 unicode"
        d[2]["hasReferences"] = "N"
        history = ({"3003"}, {audit._hash("proteins 3004")})
        refs[other]["5000"].extend([row(3005), row("00"+"300601"), row("",title="record 300602")])
        refs[y]["3007"] += [row(300600, title=""), row(300701, title="conflict")]
        refs[y]["3008"].append(row(300801))
        refs[y]["3009"].append(row(15,title="record 300802"))
        rows = c.cohort(docs,history)[y]
        seeds = rows["selected"]
        self.assertEqual(audit._search(y,d,history,audit._block(docs[other]))[0],seeds)
        self.assertEqual(len(seeds),8)
        blocked = audit._block(chain(docs[other], *refs[other].values()))
        subset = {s:refs[y][s] for s in seeds}
        actual, eligible = audit._reconstruct(d,seeds,subset,history,blocked)
        meta, expected = c.inventory(d,seeds,subset,history,blocked)
        self.assertEqual(eligible,7)
        self.assertEqual(eligible,meta["eligible"])
        self.assertEqual(actual,expected)
        self.assertEqual(len(actual[0]),1)
        self.assertFalse({"300600","300601","300602","300701","300802","15"} & set(actual[2]))

    def test_verify_metadata_only(self):
        docs, refs = trial(600, 1)
        # Keep only six complete bibliographies per year to test the threshold.
        for year in audit.YEARS:
            for key in list(refs[year])[:6]:
                refs[year][key] = [row(int(key)*100+j) for j in range(30)]
        selected = {year:s["selected"] for year,s in c.cohort(docs,EMPTY).items()}
        counts = {year:dict(hits=600,eligible=600,unique=600,selected=600,
                      ordered_sha256=h.digest(h.canonical(pids))) for year,pids in selected.items()}
        meta, parts = c.both(audit.YEARS,docs,selected,refs,EMPTY)
        data = meta,parts,(docs,selected,refs,EMPTY)
        with patch.object(audit.transport,"run",return_value=data), \
                patch.object(audit,"_receipt_check",return_value={"counts":counts}), \
                patch.object(audit,"_basis",side_effect=AssertionError()):
            result = audit.verify(Path("synthetic"))
            self.assertEqual(result["2020"]["topics"],1)
            self.assertFalse(result["2020"]["sufficient"])
            self.assertNotIn("numerical",result["2020"])
            with self.assertRaisesRegex(ValueError,"Insufficient"):
                audit.verify("synthetic",dict.fromkeys(audit.YEARS))
            parts["2020"][0][0][1][1].reverse()
            with self.assertRaisesRegex(ValueError,"assignment"):
                audit.verify("synthetic")

    def test_ledger_time(self):
        with TemporaryDirectory(dir=h.ROOT if h.ROOT.is_dir() else None) as tmp:
            root=Path(tmp)
            directory=root/"public"
            directory.mkdir()
            h.save(directory/"plan.json",dict(at="1",policy=dict(weights=c.trial.WEIGHTS)))
            h.save(directory/"selection.json",dict(at="3"))
            h.record(directory/"requests.jsonl",dict(endpoint="search",at="2",phase="request"))
            h.record(directory/"requests.jsonl",dict(endpoint="references",at="4",phase="request"))
            h.record(directory/"requests.jsonl",dict(endpoint="references",at="7",phase="request"))
            h.record(directory/"requests.jsonl",dict(endpoint="references",at="6",phase="success"))
            self.assertEqual(audit._receipt_check(root)["at"],"3")
            h.record(directory/"requests.jsonl",dict(endpoint="references",at="2",phase="request"))
            with self.assertRaisesRegex(ValueError,"chronology"):
                audit._receipt_check(root)

    def test_missing_panel(self):
        with self.assertRaisesRegex(ValueError,"Both"):
            audit.verify("synthetic",{"2020":{}})


class Credits(unittest.TestCase):
    def test_tied_rank(self):
        self.assertEqual(list(audit._top("a",["x"]*20)),[list(range(10))]*16)
        with self.assertRaisesRegex(ValueError,"Incomplete"):
            list(audit._top("x",["a"]*19))

    def test_symbolic_basis(self):
        query="title 42 title x"
        papers=[f"synthetic title {i%8} label {i}" for i in range(23)]
        papers.extend(["x","x","title","a","title 42 title x","x y z"])
        simple=c.trial.relish_corpus.ranks(query,papers)
        self.assertEqual(audit._basis(query,papers),
                         [[10**9//(60+rank) for rank in column] for column in simple])

    def test_credit_units_and_tamper(self):
        seeds=[str(i) for i in range(1,7)]
        queries={s:"unmatched" for s in seeds}
        pools=[[str(100+20*p+i) for i in range(20)] for p in range(9)]
        titles={pid:f"metadata {pid}" for pid in chain.from_iterable(pools)}
        owner={pid:seeds[i%6] for pool in pools for i,pid in enumerate(pool)}
        parts=([(seeds,pools)], queries, titles, owner)
        # With fully tied titles, the first ten positions hold two hits for
        # each of the first four queries and one for each of the other two.
        reviews=[[[v]*16 for _ in range(9)] for v in (2000,)*4+(1000,)*2]
        panel={"meta":{}, "rows":[dict(topic=1,reviews=reviews)]}
        actual=audit._credit("synthetic",parts,{},panel)
        self.assertEqual(actual["scores"],864)
        self.assertEqual(actual["rows_sha256"],sha256(audit._bytes(panel["rows"])).hexdigest())
        for bad in [True, 2000.0, 1000, 2001]:
            tampered=deepcopy(panel)
            tampered["rows"][0]["reviews"][0][0][0]=bad
            with self.assertRaisesRegex(ValueError,"credit"):
                audit._credit("synthetic",parts,{},tampered)
        parts[0][0][1][0][0],parts[0][0][1][0][10]=pools[0][10],pools[0][0]
        with self.assertRaisesRegex(ValueError,"credit"):
            audit._credit("synthetic",parts,{},panel)


class Publication(unittest.TestCase):
    def test_public_filter(self):
        seed=dict(year="2021",endpoint="search",request="a"*64,plan="b"*64,selection=None)
        start="2011-01-01T00:00:00+00:00"
        later="2011-01-01T00:00:06+00:00"
        rows=[dict(seed,attempt=1,at=start,phase="request"),
              dict(seed,attempt=1,at=start,phase="failure",status=500,error="HTTPError",body=None,delay=6),
              dict(seed,attempt=2,at=later,phase="request"),
              dict(seed,attempt=2,at=later,phase="success",body="c"*64,status=200,projection="d"*64,
                   returned=25,bytes=1823)]
        def validate():
            return package._ledger(b"".join(map(h.canonical,rows)))
        result=validate()["years"]["2021"]["search"]
        self.assertEqual((result["attempts"],result["recovered"],result["failures"]),(2,1,{"HTTPError_500":1}))
        rows[-1]["title"]="extra"
        with self.assertRaisesRegex(ValueError,"Unrecognized"):
            validate()
        del rows[-1]["title"]
        rows[-2]["at"]=start
        with self.assertRaisesRegex(ValueError,"interval"):
            validate()
        rows[-2]["at"]=later
        rows[-2]["request"]="not a digest"
        with self.assertRaisesRegex(ValueError,"Non-digest"):
            validate()


if __name__ == "__main__":
    unittest.main()
