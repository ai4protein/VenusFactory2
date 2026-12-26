"""Local structural checks with invented IDs. No network or article inputs."""
from pathlib import Path
import json
import unittest
from unittest.mock import patch

import aliases
import audit
import inventory
import title_keys


class Roster(unittest.TestCase):
    def test_removed_topics_still_connect_neighbors(self):
        import planning
        pools={1:{1,2},2:{2,3},3:{3,4},4:{5}}
        groups=planning.partition(pools,50)
        self.assertEqual(groups,[{1,2,3},{4}])
        s=planning.scenario(groups,{1:[0],2:[],3:[0],4:[0]},1)
        self.assertEqual(s["represented"],2)
        self.assertEqual(s["assumptions"]["0"]["effective_topics"],3)
        self.assertEqual(s["assumptions"]["1"]["effective_topics"],9/5)

    def test_scenarios_match_inventory(self):
        import math
        root=Path(__file__).resolve().parent
        recorded=json.loads((root/"planning.json").read_bytes())
        totals=json.loads((root/"aliases.json").read_bytes())
        for threshold,table in recorded.items():
            for minimum,values in table.items():
                base=totals["overlap"][str(int(minimum)//3)][str(100//int(threshold))]
                self.assertEqual(values["eligible"],base["topics"])
                self.assertLessEqual(values["represented"],base["components"])
                n=values["eligible"]
                ss=sum(int(k)**2*v for k,v in values["sizes"].items())
                for rho,a in values["assumptions"].items():
                    r=float(rho)
                    eff=n*n/(n*(1-r)+ss*r)
                    self.assertAlmostEqual(a["effective_topics"],eff)
                    self.assertAlmostEqual(a["standardized_difference"]*math.sqrt(eff),2.8015852181)

    def test_dropped_by_precedence(self):
        data={2017:[(1,11),(1,12),(1,13),(1,14),(1,15),(1,16)],
              2018:[(1,12),(1,17),(1,18)]}
        lookup={11:b"old",12:b"both",14:b"old",15:b"alias",16:b"a",17:b"alias",18:b"b"}
        kept,n=aliases.filter_titles(data,{"11"},{b"old"},lookup)
        self.assertEqual(dict(kept),{(2017,1):[16],(2018,1):[18]})
        self.assertEqual(dict(n[2017]),dict(historical_id=1,shared_id=1,unavailable=1,
                         historical_title=1,shared_title=1,kept=1))
        self.assertEqual(n[2018]["shared_title"],1)

    def test_cluster_transitivity(self):
        rows={(2017,1):{1,2},(2018,2):{2,3},(2018,3):{3,4},(2017,4):{5}}
        analysis=aliases.related(rows,rows,2)
        self.assertEqual((analysis["components"],analysis["links"],
                          analysis["cross_year"],analysis["largest"]),(2,2,1,3))

    def test_count_shared_id_in_both_years(self):
        out=audit.census({2017:[(1,12),(2,13)],2018:[(2,12),(3,14)]},{"13"})
        self.assertEqual(out["years"][2017]["unique_only"],0)
        self.assertEqual(out["years"][2018]["unique_only"],1)
        self.assertEqual(out["recurring_raw"],1)

    def test_metadata_event_counts(self):
        root=Path(__file__).resolve().parent
        events=[json.loads(line) for line in (root/"metadata.jsonl").read_bytes().splitlines()]
        self.assertEqual(len(events),62)
        sizes=returned=0
        for i in range(31):
            a,b=events[2*i:2*i+2]
            self.assertEqual(a["event"],"request")
            self.assertEqual(b["event"],"success")
            self.assertEqual((a["request"],a["page"],a["attempt"]),(b["request"],i,1))
            self.assertEqual((b["page"],b["attempt"]),(i,1))
            sizes+=a["requested"]
            returned+=b["count"]
        self.assertEqual((sizes,returned),(30596,30569))

    def test_archived_projections(self):
        root=Path(__file__).resolve().parent
        events=[json.loads(line) for line in (root/"events.jsonl").read_bytes().splitlines()]
        for year,pin in audit.PINS.items():
            rows=[v for v in events if v.get("year")==year and "projection" in v]
            self.assertTrue(rows)
            for rec in rows:
                self.assertEqual((rec["projection"],rec["topics"]),(pin,{2017:30,2018:50}[year]))

    def test_frozen_totals(self):
        root=Path(__file__).resolve().parent
        aliases=json.loads((root/"aliases.json").read_bytes())
        ids=json.loads((root/"roster.json").read_bytes())
        for year,row in aliases["years"].items():
            self.assertEqual(sum(row["filter_counts"].values()),ids["years"][year]["pmid_pairs"])
            self.assertEqual(sum(row["filter_counts"][k] for k in ("unavailable","shared_title",
                             "historical_title","kept")),ids["years"][year]["unique_only"])
        for n,grids in aliases["overlap"].items():
            for record in grids.values():
                clusters=record["clusters_by_size"]
                self.assertEqual(sum(int(x)*m for x,m in clusters.items()),record["topics"])
                self.assertEqual(sum(clusters.values()),record["components"])

    def test_no_network_in_archive(self):
        with patch.object(inventory,"read",side_effect=AssertionError), \
             patch.object(title_keys,"request",side_effect=AssertionError):
            for fn in (inventory.main,title_keys.collect):
                with self.assertRaises(RuntimeError):
                    fn()


if __name__=="__main__":
    unittest.main()
