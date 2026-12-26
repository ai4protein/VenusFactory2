"""Hand-built selection traces. No imports from the screening or model code."""
import csv
from hashlib import sha256
from io import StringIO
import unittest

from scripts.evidence_lab import check_active_reference as audit


def example(warm=False):
    """109 documents. Five positives besides seed, or a 12-paper positive run."""
    def order(uid):
        return sha256(("vf-seed-v1|study|" + uid).encode()).digest()

    ids = sorted((f"W{i}" for i in range(109)), key=order)
    positives = set(range(12)) if warm else {0, 2, 10, 15, 20, 21}
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(["work", "initial", "label", *audit.FEATURES])
    for i in reversed(range(109)):
        writer.writerow([ids[i], i, int(i in positives), *([500]*6 if i >= 10 else [""]*6)])
    start = 13 if warm else 10
    info = dict(family="topic", n=109, positives=len(positives))
    row = dict(review="study", family="topic", budget=21, n=109, total=len(positives)-1,
               pilot_hits=9 if warm else 1, prefix=ids[:10])
    for arm, widths in (("fixed", [21-start]), ("iterative", [2]*4 if warm else [3, 3, 3, 2])):
        batches, cursor = [], start
        for size in widths:
            batches.append(ids[cursor:cursor+size])
            cursor += size
        hits = 11 if warm else 4
        row[arm] = dict(warm=ids[10:start], batches=batches, hits=hits, recall=hits/row["total"])
    return row, info, buf.getvalue().encode()


class ActiveAudit(unittest.TestCase):
    def test_seed_charged_and_excluded_from_hits(self):
        row, tail = audit.verify_review(*example())
        self.assertEqual((row["budget"], row["target"], row["pilot"], row["warm"]), (21, 5, 1, 0))
        self.assertEqual((row["fixed"], row["iterative"]), (4, 4))
        self.assertEqual(len(tail), 99)

    def test_startup_includes_first_negative(self):
        row, info, raw = example(warm=True)
        summary, _ = audit.verify_review(row, info, raw)
        self.assertEqual(summary["warm"], 3)
        row["fixed"]["warm"].pop()
        with self.assertRaisesRegex(ValueError, "startup"):
            audit.verify_review(row, info, raw)

    def test_reject_repeated_unknown_charged_or_out_of_order_ids(self):
        for why in ("old", "unknown", "repeat", "first", "width", "prefix", "hits", "recall"):
            row, info, raw = example()
            batches = row["iterative"]["batches"]
            if why == "old":
                batches[1][0] = row["prefix"][0]
            elif why == "unknown":
                batches[3][1] = "W9999"
            elif why == "repeat":
                batches[-1][0] = batches[0][0]
            elif why == "first":
                batches[0].reverse()
            elif why == "width":
                batches[3].insert(0, batches[2].pop())
            elif why == "prefix":
                row["prefix"].reverse()
            else:
                row["fixed"][why] += 1
            with self.subTest(why=why), self.assertRaises(ValueError):
                audit.verify_review(row, info, raw)

    def test_independent_weighted_order_and_lexicographic_ties(self):
        row = dict(budget=3, pilot=1)
        tail = [("W2", 1, (6, 1)), ("W10", 0, (6, 5)), ("W3", 1, (7, 0))]
        tail = [(i, y, v + (0,)*4) for i, y, v in tail]
        policy = dict(cut=1, low=[0, 1, 0, 0, 0, 0], high=[1, 0, 0, 0, 0, 0])
        self.assertEqual(audit.g4_hits(row, tail, policy), 2)
        tail[-1] = ("W3", 0, tail[-1][2])
        self.assertEqual(audit.g4_hits(row, tail, policy), 1)
        self.assertEqual(audit.g4_hits(row, tail, dict(policy, cut=2)), 2)

    def test_family_weights_direction_and_missed_counts(self):
        def build(family, fixed, iterative, g4):
            return dict(family=family, target=4, budget=20, warm=0, fixed=fixed, iterative=iterative,
                        g4={c: g4 for c in audit.CHAINS})
        reviews = [build("A", 0, 2, 2), build("A", 2, 4, 2), build("B", 4, 4, 4)]
        summary = dict(reviews=3, families=2, complete=3, coverage=1.0,
                       family_means={"A": dict(fixed=.25, iterative=.75), "B": dict(fixed=1, iterative=1)},
                       macro=dict(fixed=.625, iterative=.875, iterative_minus_fixed=.25))
        result = audit.summarize(reviews, summary)
        self.assertEqual(result["g4_minus"]["fixed"]["pp"], 12.5)
        self.assertEqual(result["g4_minus"]["iterative"]["pp"], -12.5)
        self.assertEqual(result["g4_minus"]["fixed"]["ties"], 1)
        self.assertEqual(result["g4_minus"]["fixed"]["chain_se"], 0)
        self.assertEqual(result["missed"], dict(fixed=6, iterative=2, g4_by_chain=[4]*6, g4_mean=4))
        summary["family_means"]["A"]["fixed"] += .01
        with self.assertRaisesRegex(ValueError, "family_means"):
            audit.summarize(reviews, summary)

    def test_untrusted_numeric_and_duplicate_fields(self):
        with self.assertRaises(ValueError):
            audit.load(b'{"hits": 2, "hits": 3}')
        with self.assertRaises(ValueError):
            audit.matches(1, True, "counts")
        with self.assertRaises(ValueError):
            audit.matches(.5, float("nan"), "recall")
