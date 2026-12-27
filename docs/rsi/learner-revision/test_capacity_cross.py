"""Cross-check eligibility under collisions and overlapping histories."""
from random import Random
import unittest

import era_capacity as cap
from test_verify_era import _Synthetic, _hash


def compare(db):
    out = cap.classify(db.years,db.rows,db.inputs,db.extra)
    other = db.check()
    counts = cap.era_screen.audit(db.years,db.inputs)
    cap.compare(out,other,counts)
    return out


class CrossCheck(unittest.TestCase):
    def test_probes_include_known_aliases(self):
        d = _Synthetic()
        row = d.add(1982,"a")
        d.inputs[3].add(row["title"])
        d.inputs[3].add(_hash("doi"))
        d.add(1983,"a",doi=[_hash("doi")])
        d.add(1984,"c",3)
        d.add(1987,"c")
        d.add(1986,"a",24)
        first,second = compare(d)["periods"]
        self.assertEqual(first["flow"],dict(included=3,prior_doi=1,prior_title=1))
        self.assertEqual(second["tiers"]["unseen"]["papers"],24)

    def test_extreme_imbalance(self):
        d = _Synthetic()
        for y in (1980,1987):
            d.add(y,"removed",50)
            d.add(y,"overlap",24 if y==1980 else 1)
            d.add(y,str(y),23)
            d.add(y,"seen"+str(y),25)
            d.extra["others"].add(_hash("seen"+str(y)))
        d.extra["excluded"].add(_hash("removed"))
        result = compare(d)
        self.assertFalse(result["sufficient"])
        self.assertEqual(result["shared_journals"],1)
        for data in result["periods"]:
            self.assertEqual(data["tiers"]["unseen"]["small_papers"],23)
            self.assertEqual(data["tiers"]["untrained"]["large_journals"],1)

    def test_mixed_sources(self):
        rand = Random(8729)
        for _ in range(8):
            d = _Synthetic()
            for i in range(1000):
                y = rand.randrange(1980,1990)
                record = d.add(y,"v"+str(rand.randrange(18)))
                flags = rand.randrange(26)
                if flags<4:
                    k = record["paper"]
                    d.inputs[flags].add(_hash(k) if flags==3 else k)
                elif flags==4:
                    d.years[1980+(y-1979)%10].append(record["paper"])
                elif flags==5:
                    d.extra["titles"].add(bytes.fromhex(record["title"]))
                elif flags==6:
                    record["doi"] = [_hash("old")]
                    d.extra["dois"].add(_hash("old"))
                elif flags==7:
                    record["title"] = d.rows[0]["title"]
                elif flags in (8,9,10):
                    record[("manual","literal","complete")[flags-8]] = False
                elif flags==11:
                    record["completion"] += 3
            for k in ("excluded","trained","others"):
                d.extra[k].update(_hash("v"+str(i)) for i in rand.sample(range(18),4))
            compare(d)
