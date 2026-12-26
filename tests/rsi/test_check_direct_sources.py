"""Only synthetic titles. Every path to an external inventory is mocked."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from scripts.evidence_lab import check_direct_sources as audit


def example(offset, qletter, dletter):
    seeds = [str(offset+i) for i in range(6)]
    queries = {s: qletter*(i+3) for i, s in enumerate(seeds)}
    titles = {str(offset+100+i): dletter*(i+3) for i in range(180)}
    owner = {p: seeds[i//30] for i, p in enumerate(titles)}
    pools = [[] for _ in range(9)]
    for i, pid in enumerate(sorted(titles, key=lambda p: sha256(("vf-trial-pool|"+p).encode()).hexdigest())):
        pools[i % 9].append(pid)
    for pool in pools:
        pool.sort(key=lambda p: sha256(("vf-trial-tie|"+p).encode()).hexdigest())
    groups = [(seeds, pools)]
    weights = ["01000", "11111", "10000", "00100", "00010", "00001",
               "11000", "10100", "10010", "10001", "01100", "01010", "01001",
               "00110", "00101", "00011"]
    meta = dict(topics=1, reviews=6, candidates=180, pool_sizes=[[20]*9],
                methods=["bm25", "coverage", "trigram", "tfidf", "jaccard"],
                weights=[list(map(int, w)) for w in weights],
                assignment_sha256=audit._digest([groups, owner]),
                titles_sha256=audit._digest([queries, titles]))
    used = (set(map(int, queries.keys() | titles.keys())), set(queries.values()) | set(titles.values()))
    overlap = {f"overlap_{s}_{k}": 0 for s in ("full2023", "used2023", "history")
               for k in ("id", "title")}
    source = meta, (groups, queries, titles, owner), used, ([], {}, {}, {"overlap.json": json.dumps(overlap)})
    # No title shares words or trigrams with a query. All rankings are the
    # input order, so the leading ten elements determine all sixteen credits.
    data = [[[sum(owner[p] == seed for p in pool[:10])*1000]*16 for pool in pools] for seed in seeds]
    return source, dict(meta=deepcopy(meta), rows=[dict(topic=1, reviews=data)])


class DirectSourceTests(TestCase):
    def setUp(self):
        self.first, first = example(1000, "a", "b")
        self.second, second = example(2000, "c", "d")
        self.panel = {"2023": first, "2022": second}
        self.past = ({999}, {"old"}, {})
        self.full = (self.first[2][0] | {998}, self.first[2][1] | {"unused"})

    def verify(self):
        extended = self.past[0] | self.full[0], self.past[1] | self.full[1], {}
        folder = Path("mock-only")

        def read(root, year, history):
            self.assertEqual(root, folder)
            self.assertEqual(history, self.past if year == "2023" else extended)
            return self.first if year == "2023" else self.second

        with patch.object(audit.direct_panels, "_history", return_value=self.past), \
             patch.object(audit.direct_panels, "_year", side_effect=read), \
             patch.object(audit.direct_panels, "_extend", return_value=(extended, self.full)), \
             patch.object(audit.direct_panels, "build", side_effect=AssertionError("main scorer used")):
            return audit.verify(folder, self.panel)

    def test_all_scores_verified_without_the_primary_scorer(self):
        result = self.verify()
        self.assertEqual(result, json.loads(json.dumps(result)))
        for year, panel in self.panel.items():
            self.assertEqual(result[year]["scores"], 864)
            self.assertEqual(result[year]["top_ten_entries"], 8640)
            self.assertEqual(result[year]["query_pools"], 54)
            self.assertEqual(result[year]["rows_sha256"], audit._digest(panel["rows"]))
        self.assertNotEqual(result["2023"]["top_ten_sha256"], result["2022"]["top_ten_sha256"])

    def test_independent_fusion_and_tie_break(self):
        a = list(range(1, 21))
        b = a.copy()
        b[9], b[10] = b[10], b[9]
        selected = list(audit._top_tens([a, b, a, b, a], 20))
        self.assertEqual(len(selected), 16)
        self.assertEqual(selected[0], list(range(9))+[10])
        self.assertEqual(selected[1], list(range(10)))
        self.assertEqual(selected[6], list(range(10)))  # Equal fused scores for 9 and 10.
        self.assertEqual(selected[11], list(range(9))+[10])
        with self.assertRaises(ValueError):
            list(audit._top_tens([a, a, b, a, [1]*20], 20))

    def test_final_credit_and_invalid_numeric_type(self):
        vector = self.panel["2022"]["rows"][0]["reviews"][-1][-1]
        vector[-1] = (vector[-1]+1000) % 11000
        with self.assertRaisesRegex(ValueError, "Credit mismatch"):
            self.verify()
        self.panel["2023"]["rows"][0]["reviews"][0][0][0] = False
        with self.assertRaisesRegex(ValueError, "Invalid credit"):
            self.verify()

    def test_assignment_tampering_with_updated_digest(self):
        meta, (groups, _, _, owner), _, _ = self.first
        pool = groups[0][1][0]
        pool.reverse()
        meta["assignment_sha256"] = audit._digest([groups, owner])
        self.panel["2023"]["meta"] = deepcopy(meta)
        with self.assertRaisesRegex(ValueError, "tie order"):
            self.verify()

    def test_block_every_historical_hit_and_unretained_alias(self):
        self.full[1].add(next(iter(self.second[2][1])))
        with self.assertRaisesRegex(ValueError, "Cross-year"):
            self.verify()
        self.full[1].difference_update(self.second[2][1])
        self.past[0].add(next(iter(self.first[2][0])))
        with self.assertRaisesRegex(ValueError, "exclusion"):
            self.verify()

    def test_ranker_order_and_missing_rows(self):
        weights = self.first[0]["weights"]
        weights[0], weights[1] = weights[1], weights[0]
        self.panel["2023"]["meta"] = deepcopy(self.first[0])
        with self.assertRaisesRegex(ValueError, "Ranker order"):
            self.verify()
        weights[0], weights[1] = weights[1], weights[0]
        self.panel["2023"]["meta"] = deepcopy(self.first[0])
        self.panel["2023"]["rows"] = []
        with self.assertRaisesRegex(ValueError, "Missing numerical"):
            self.verify()
