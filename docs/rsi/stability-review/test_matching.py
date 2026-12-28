"""Simulated outlet selection and handling of inconsistent index records."""
import json
from unittest import TestCase, main
from unittest.mock import patch

import collect
import matching


def sample(n):
    return {(f"issn{i}", f"name{i}"):
            [(f"2025-{m:02d}-{j+1:02d}", str(10000*i+m*100+j),
              (f"a{i}-{m}-{j}", f"b{i}-{m}-{j}"), (1, 0))
             for j in range(12) for m in (1, 6)] for i in range(n)}


class Population(TestCase):
    def test_endpoints_and_exhaustion(self):
        for n, tasks, groups in ((319, 0, 0), (320, 1, 32), (639, 1, 63),
                                  (640, 2, 32), (650, 2, 32)):
            with self.subTest(n=n):
                data, info = matching.allocate(sample(n))
                self.assertEqual(len(data), tasks)
                self.assertEqual(info["outlets"], groups*10*tasks)
                self.assertEqual(info["distinct_pairs"], groups*120*tasks)
                for label, blocks in data.items():
                    self.assertEqual(len(blocks), groups)
                    for block in blocks:
                        expected = [3 if label == "title" else 0]*4
                        self.assertEqual(block["support"], [expected]*4)
                        self.assertEqual(block["targets"], [expected]*6)

    def test_historical_pivot_preserves_membership_and_counts_removals(self):
        pool = sample(330)
        earlier = {key:[(d.replace("2025", "1986" if d[5:7]=="01" else "1997"),k,x,y)
                       for d,k,x,y in rows] for key,rows in pool.items()}
        data, info = matching.allocate(earlier, pivot="1992-01-01")
        self.assertEqual((data,info),matching.allocate(pool))
        self.assertEqual(info["groups_per_task"],33)
        for row in info["allocation_counts"]:
            self.assertEqual(row["shared"],0)
            self.assertEqual(row["selected"]+row["reused"],330)

    def test_global_signature_overlap(self):
        pool = sample(320)
        one, two = list(pool)[:2]
        pool[two] = [(d, k, v, y) for (d, k, _, y), (_, _, v, _) in
                     zip(pool[two], pool[one], strict=True)]
        # The two periods still have disjoint pairs. Force the collision in both.
        for key in (one, two):
            pool[key] = [(d, k, (d[-2:]+"x", d[-2:]+"y"), y) for d,k,_,y in pool[key]]
        data, info = matching.allocate(pool)
        self.assertFalse(data)
        self.assertEqual(info["complete"], 31)

    def test_labels_do_not_change_selected_roles(self):
        # Each endpoint gets its own four base-four digits per outlet and period.
        pool = sample(660)
        def labelled(flip):
            out = {}
            for index,(outlet, rows) in enumerate(pool.items()):
                out[outlet] = []
                for d,k,x,_ in rows:
                    identity = index*2 + int(d[5:7] == "06")
                    j = int(d[-2:])-1
                    def bit(offset):
                        digit = identity//(4**(j//3+offset)) % 4
                        return int((j%3 < digit) != flip)
                    out[outlet].append((d,k,x,(bit(0),bit(1))))
            return matching.allocate(out)
        original, before = labelled(False)
        inverted, after = labelled(True)
        self.assertEqual(before,after)
        self.assertEqual(before["tasks"],["title","access"])
        for key in before["tasks"]:
            for a,b in zip(original[key],inverted[key],strict=True):
                for role in ("support","targets"):
                    self.assertEqual(a[role],[[3-x for x in row] for row in b[role]])

    def test_selection_never_reads_labels(self):
        pool = sample(319)
        masked = {key: [(d,k,x,None) for d,k,x,_ in rows] for key,rows in pool.items()}
        self.assertEqual(matching.allocate(pool), matching.allocate(masked))

    @patch.object(collect.intake, "log")
    @patch.object(collect, "log")
    def test_fetch_reconciliation(self, page_log, membership_log):
        rows = [dict(source="MED", id=str(k+1), title="One protein", firstPublicationDate=day,
                     isOpenAccess=flag) for k,(day,flag) in enumerate(
                         (("2025-01-01","Y"), ("2025-02-01","N"), ("2025-01-02",None)))]
        raw = dict(hitCount=3, resultList=dict(result=rows+[rows[0]]))
        with patch.object(collect.a,"fetch",return_value=json.dumps(raw)), patch.object(collect.a,"log"):
            selected, info = collect.month(1)
        self.assertEqual([v[3] for v in selected], ["2025-01-01","",""])
        self.assertEqual(info["count"], 3)
        self.assertEqual((info["bad_dates"],info["missing_flags"]), (1,1))
        raw["resultList"]["result"][-1] = dict(rows[0],isOpenAccess="N")
        with patch.object(collect.a,"fetch",return_value=json.dumps(raw)), patch.object(collect.a,"log"):
            with self.assertRaises(ValueError):
                collect.month(1)


if __name__ == "__main__":
    main()
