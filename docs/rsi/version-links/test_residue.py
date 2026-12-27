"""In-memory tests of component exclusion and aggregate reporting."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import reader
import residue as r
import screen


def prior():
    return tuple(set() for _ in range(5))


def pair(i, journal="common"):
    med, ppr = str(i), f"PPR{i}"

    def record(number, link):
        return dict(number=number, title=r.digest("title"+number), doi=r.digest("doi"+number),
                    tokens=[r.digest(number)[:24]], links=[link], others=[], ambiguous=False,
                    date="2020-03-07", literal=False)

    return (dict(record(med, ppr), venue=r.digest(journal), elife=False, year=2020),
            dict(record(ppr, med), family=[ppr], family_missing=False))


def inventory(*pairings):
    return ([a for a, _ in pairings], {b["number"]:b for _, b in pairings if b is not None})


def group(pairing):
    return next(screen.components(*inventory(pairing)))


class Residue(unittest.TestCase):
    def test_venue_and_dangling_coverage(self):
        a, b = pair(1)
        b["family"].append("PPR77")
        c, d = pair(2)
        d.update(family_missing=True)
        e, f = pair(3, "barred")
        f.update(others=["888"])
        g, _ = pair(4, "barred")
        g.update(others=["PPR55"])
        data = inventory((a,b), (c,d), (e,f), (g,None), pair(5,"new"))
        groups, stats = r.build(*data, prior(), set())
        index = r.index(groups)
        self.assertEqual(index.numbers, {"1","2","3","4","5","888","PPR1","PPR2","PPR3",
                                         "PPR4","PPR5","PPR55","PPR77"})
        self.assertEqual(len(index.titles), 9)
        self.assertEqual(len(index.dois), 9)
        self.assertEqual(stats["venues"], dict(both=1, eligible_only=1, excluded_only=1, all=3))
        self.assertEqual(stats["dangling_ppr"], 3)
        self.assertEqual(stats["dangling_med"], 1)
        self.assertEqual(stats["eligible"]["with_unobserved_family_members"], 1)
        self.assertEqual(stats["all"]["family_size_including_self"],
                         {"flagged":{"1":1}, "unflagged":{"1":2, "2":1}})
        self.assertEqual(stats["only_family_flag"], 1)
        self.assertNotIn("PPR", json.dumps(stats))
        self.assertNotIn(d["doi"], json.dumps(stats))
        for i in (77, 55, 4, 888):
            self.assertTrue(r.overlap(group(pair(i, "next")), index)["numbers"])
        x, y = pair(101)
        flags = r.overlap(group((x,y)), index)
        self.assertFalse(flags["document"])
        self.assertTrue(flags["eligible_venue"] and flags["excluded_venue"])
        x["title"], y["doi"] = d["title"], g["doi"]
        flags = r.overlap(group((x,y)), index)
        self.assertTrue(flags["document"] and flags["titles"] and flags["dois"])
        self.assertFalse(flags["numbers"])

    def test_transitive_and_order(self):
        a, b = pair(1)
        c, d = pair(2)
        e, f = pair(3)
        b["family"].append("PPR77")
        d["family"].append("PPR77")
        e["title"] = c["title"]
        data = [(a,b), (c,d), (e,f)]
        groups, stats = r.build(*inventory(*data), prior(), set())
        self.assertEqual((groups, stats), r.build(*inventory(*reversed(data)), prior(), set()))
        self.assertEqual(len(groups), 1)
        self.assertEqual(stats["flow"], {"multiple_records":3})
        self.assertEqual(stats["all"]["distinct_unobserved_members"], 1)
        self.assertEqual(stats["all"]["unobserved_member_occurrences"], 2)
        self.assertEqual(stats["all"]["records_with_unobserved_members"], 2)
        x, y = pair(204)
        y["family"].append("PPR77")
        self.assertTrue(r.overlap(group((x,y)), r.index(groups))["document"])

    def test_flag_diagnostic_requires_all_other_conditions(self):
        rows = [pair(i) for i in range(1, 7)]
        for _, p in rows:
            p["family_missing"] = True
        rows[1][1]["date"] = "2022-01-01"
        rows[2][1]["date"] = ""
        rows[3][0]["date"] = "2019-01-01"
        rows[4][0]["date"] = "2021-01-01"
        rows[5][1]["others"].append("304")
        old = prior()
        old[0].add("5")
        before = deepcopy(rows)
        groups, stats = r.build(*inventory(*rows), old, set())
        self.assertEqual(before, rows)
        self.assertEqual(stats["only_family_flag"], 1)
        self.assertEqual(stats["eligible"]["med"], 0)
        self.assertTrue(all(not g["eligible"] for g in groups))
        all_rows = stats["all"]
        self.assertEqual(all_rows["first_year_vs_med_year"], {"same":4, "earlier":1, "later":1})
        self.assertEqual(all_rows["preprint_vs_med"],
                         dict(same_day=2, missing_date=1, preprint_later=2, preprint_earlier=1))
        self.assertEqual(all_rows["first_date_after_2021"], 1)
        self.assertEqual(all_rows["first_date_missing"], 1)

    def test_reject_omissions_and_ambiguous_index(self):
        ids, med, pre = group(pair(1))
        self.assertRaises(ValueError, r.keys, (ids-{"PPR1"}, med, pre))
        groups, _ = r.build(*inventory(pair(1), pair(2)), prior(), set())
        for name in ("numbers", "titles", "dois"):
            bad = deepcopy(groups)
            bad[1][name] = bad[0][name]
            self.assertRaises(ValueError, r.index, bad)
        self.assertRaises(ValueError, r.index, list(reversed(groups)))

    def test_bound_replay_and_public_privacy(self):
        old = prior()
        papers, pre = inventory(pair(10412))
        pairs, report = screen.screen(papers, pre, old, set())
        receipt = dict(med_projection=r.digest(r.wire(papers)), preprint_projection=r.digest(r.wire(pre)))
        base, local = Path("public"), Path("private")
        files = {base/name:r.wire({}) for name in r.SOURCES}
        files[base/"dated_collection.json"] = r.wire(receipt)
        report.update(source=r.digest(r.wire(receipt)), history={})
        files[base/"screen.json"] = r.wire(report)
        files[local/"eligible.json"] = r.wire(pairs)
        original = r.wire(files[base/"screen.json"].decode())

        def store(path, value):
            files[path] = r.wire(value)

        mods = dict(history=SimpleNamespace(summary=lambda _:{}),
                    check_dated=SimpleNamespace(verify_closed=lambda:receipt),
                    recover=SimpleNamespace(collect=lambda live:(papers,pre) if live is False else None))
        with patch.dict(sys.modules, mods), patch.object(reader, "BASE", base), \
                patch.object(reader, "PRIVATE", local), patch.object(reader, "save", store), \
                patch.object(r, "private", lambda k:files[local/k]), \
                patch.object(r, "public", lambda k:files[base/k]), patch.object(screen, "schema", set):
            r.run(old)
            self.assertIn("10412", r.load().numbers)
            self.assertIn(b"PPR10412", files[local/"residue.json"])
            self.assertNotIn(b"PPR10412", files[base/"residue.json"])
            self.assertNotIn(papers[0]["title"].encode(), files[base/"residue.json"])
            self.assertEqual(original, r.wire(files[base/"screen.json"].decode()))
            for changed in [local/"residue.json", base/"screen.json", base/"dated_log.json"]:
                files[changed] += b" "
                self.assertRaises(ValueError, r.load)
                files[changed] = files[changed][:-1]
