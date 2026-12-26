"""Checks on synthetic groups and the two exposed historical score panels."""
from collections import Counter
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from scripts.evidence_lab import direct_pairs as pairs


def group(topic=1):
    return dict(topic=topic, reviews=[[[0]*16 for _ in range(9)] for _ in range(6)])


def ordered(prefix, ids):
    return sorted(ids, key=lambda i: sha256(f"{prefix}|{i}".encode("ascii")).hexdigest())


class DirectPairs(unittest.TestCase):
    def test_fixed_orientation_and_observation_order(self):
        row = group()
        for q, review in enumerate(row["reviews"]):
            for pool, values in enumerate(review):
                values[:] = [(1+q*9+pool)*r for r in range(16)]
        result = pairs.paired(2025, row)
        self.assertEqual(len(result), 144)
        first = [1, 13, 3, 0, 7, 2, 8, 12, 14, 6, 10, 15, 11, 9, 4, 5]
        self.assertEqual([i for pair in result[:8] for i in pair[:2]], first)
        for n in range(18):
            q, period = divmod(n, 3)
            block = result[8*n:8*n+8]
            indices = [i for pair in block for i in pair[:2]]
            self.assertEqual(sorted(indices), list(range(16)))
            self.assertEqual(indices, ordered(f"vf-direct-pairs-v1|2025|1|{q}|{3*period}", range(16)))
            for a, b, x, y, z in block:
                self.assertEqual([x, y, z], [(b-a)*(1+3*n+i) for i in range(3)])
        self.assertNotEqual([r[:2] for r in result], [r[:2] for r in pairs.paired(2024, row)])

    def test_future_scores_do_not_reorder_or_rewrite_earlier_signals(self):
        original = group()
        changed = deepcopy(original)
        for q in changed["reviews"]:
            for pool in q[2::3]:
                pool[:] = [100*i for i in range(16)]
        a, b = (pairs.paired(2025, row) for row in (original, changed))
        self.assertEqual([v[:4] for v in a], [v[:4] for v in b])
        self.assertTrue(all(v[-1] != 0 for v in b))
        frozen = dict(prior=[[j-i for j in range(16)] for i in range(16)])
        expected = Counter((j-i, x, y, z) for i, j, x, y, z in b)
        self.assertEqual(pairs.episodes(2025, changed, frozen), expected)
        self.assertEqual(pairs.episodes(2025, original, dict(prior=[[0]*16]*16)), {(0, 0, 0, 0): 144})

    def test_signed_prior_rounds_once_and_is_separate_from_learning(self):
        panels = {year: [group(i) for i in range(1, 90)] for year in (2024, 2025)}
        order = ordered("vf-direct-split-v1|2025", range(1, 90))
        panels[2025][order[0]-1]["reviews"][0][0][:3] = [918, 2754, 0]
        plan, batches, calibration = pairs._design(panels, {})
        self.assertEqual(plan["denominator"], 1836)
        self.assertEqual(plan["prior"][0][:3], [0, 1, 0])
        self.assertEqual(plan["prior"][1][2], -2)
        self.assertEqual(plan["prior"][2][1], 2)
        panels[2025][order[17]-1]["reviews"][0][0][1] = 8000
        after, same_batches, new_cal = pairs._design(panels, {})
        self.assertEqual(after, plan)
        self.assertEqual(same_batches, batches)
        self.assertNotEqual(new_cal, calibration)
        panels[2025][order[29]-1]["reviews"][0][0][0] = 9000
        later, new_batches, unchanged = pairs._design(panels, {})
        self.assertEqual(later, plan)
        self.assertEqual(unchanged, new_cal)
        for c in range(1, 7):
            self.assertEqual(sum(a != b for a, b in zip(batches[c], new_batches[c], strict=True)), 1)

    def test_two_historical_panels_and_every_partition(self):
        plan, batches, calibration = pairs.design()
        self.assertEqual(plan, json.loads(json.dumps(plan, allow_nan=False)))
        self.assertEqual(calibration.total(), 3456)
        self.assertEqual(set(batches), set(range(1, 7)))
        self.assertEqual(plan["batches"]["1"][0], {"2025": [22, 4, 41, 46], "2024": [12, 13, 39, 59]})
        totals = [0]*16
        for year in ("2025", "2024"):
            raw = (pairs.ROOT/plan["sources"][year]["path"]).read_bytes().replace(b"\r\n", b"\n")
            self.assertEqual(sha256(raw).hexdigest(), plan["sources"][year]["sha256"])
            rows = json.loads(raw)["rows"]
            order = ordered(f"vf-direct-split-v1|{year}", range(1, 90))
            self.assertEqual(plan["splits"][year],
                             dict(prior=order[:17], calibration=order[17:29], training=order[29:]))
            for topic in order[:17]:
                for review in rows[topic-1]["reviews"]:
                    for col, values in enumerate(zip(*review, strict=True)):
                        totals[col] += sum(values)
            for c, chain in batches.items():
                self.assertEqual([b.total() for b in chain], [1152]*15)
                received = [t for batch in plan["batches"][str(c)] for t in batch[year]]
                self.assertEqual(received, ordered(f"vf-direct-train-v1|{year}|{c}", order[29:]))
                self.assertTrue(set(received).isdisjoint(order[:29]))
        self.assertEqual(plan["totals"], totals)
        self.assertEqual(plan["prior"], [[round(Fraction(y-x, 1836)) for y in totals] for x in totals])

    def test_reject_title_inputs_wrong_years_and_unverified_sources(self):
        for row in (dict(group(), title="not numeric"), group(True), group(0),
                    dict(topic=1, reviews=[[]]*6), dict(topic=1, reviews=None)):
            with self.assertRaises(ValueError):
                pairs.paired(2024, row)
        for year in (True, "2025", 2025., 0):
            with self.assertRaises(ValueError):
                pairs.paired(year, group())
        for value in (None, -1, 10001, True, "5000", 1.25):
            bad = group()
            bad["reviews"][5][8][15] = value
            with self.assertRaises(ValueError):
                pairs.paired(2024, bad)
        with self.assertRaises(ValueError):
            pairs.episodes(2024, group(), dict(prior=[[1]*16]*16))
        with patch.object(Path, "read_bytes", return_value=b"{}"), self.assertRaisesRegex(ValueError, "digest"):
            pairs.design()

    def test_exclusion_lineage_and_ranker_mapping(self):
        metadata = dict(topics=89, reviews=534, weights=[1], methods=["m"], source_sha256="s",
                        cohort_sha256="c", titles_sha256="t", assignment_sha256="a")
        for change in (dict(prior_source_sha256="other"), dict(prior_cohort_sha256="other"),
                       dict(methods=["new"]), dict(weights=[2])):
            older = dict(metadata, prior_source_sha256="s", prior_cohort_sha256="c")
            older.update(change)
            files = [json.dumps(dict(meta=m, rows=[])).encode() for m in (metadata, older)]
            sources = {year: (str(year), sha256(raw).hexdigest())
                       for year, raw in zip((2025, 2024), files, strict=True)}
            with patch.object(pairs, "SOURCES", sources), patch.object(Path, "read_bytes", side_effect=files):
                with self.assertRaisesRegex(ValueError, "provenance"):
                    pairs.design()
