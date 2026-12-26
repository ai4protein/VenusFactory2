"""Synthetic active screening. Core tests run without third-party ML libraries."""
from __future__ import annotations

import csv
from importlib.util import find_spec
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from scripts.evidence_lab import benchmark_screen_active as active


class ActiveReference(unittest.TestCase):
    def test_only_read_labels_reach_fit_and_final_batch_fills_budget(self):
        ids = [f"W{i:03}" for i in range(109)]
        selected = []
        seen = []

        class Labels:
            def __getitem__(self, key):
                self_test.assertEqual(selected[len(seen)], key)
                seen.append(key)
                return int(key == ids[0])

        self_test = self
        for count, sizes in ((1, [11]), (4, [3, 3, 3, 2])):
            sizes_left = list(sizes)
            seen.clear()
            selected[:] = ids[:10]

            def model(docs):
                self.assertEqual(list(docs), ids)

                def rank(known, remaining):
                    self.assertEqual(list(known), selected)
                    self.assertEqual(seen, selected)
                    self.assertEqual(sorted(set(ids) - set(selected)), list(remaining))
                    selected.extend(remaining[:sizes_left.pop(0)])
                    return list(remaining)

                return rank

            result = active.screen(dict.fromkeys(ids), Labels(), ids[:10], ids[10:], count, factory=model)
            self.assertEqual([len(b) for b in result["batches"]], sizes)
            self.assertEqual(seen, ids[:21])
            self.assertEqual(result["hits"], 0)

    def test_no_oracle_negative_and_budget_exhaustion(self):
        docs = dict.fromkeys(range(100))
        labels = dict.fromkeys(docs, 1)
        ids = list(docs)
        for first_negative, warm, sizes in ((12, 3, [2, 2, 2, 1]), (30, 10, [])):
            y = {**labels, first_negative: 0}
            log = []

            def factory(_):
                log.append(1)
                return lambda known, remaining: list(remaining)

            result = active.screen(docs, y, ids[:10], ids[10:], 4, factory=factory)
            self.assertEqual(result["warm"], ids[10:10+warm])
            self.assertEqual([len(x) for x in result["batches"]], sizes)
            self.assertEqual(len(log), int(bool(sizes)))
            self.assertEqual(result["hits"], 19 - int(first_negative < 20))

    def test_invalid_ranker_never_causes_a_repeat(self):
        docs = dict.fromkeys(range(100))
        ids = list(docs)
        with self.assertRaisesRegex(ValueError, "Incomplete ranking"):
            active.screen(docs, {**dict.fromkeys(ids, 0), 0: 1}, ids[:10], ids[10:], 4,
                          factory=lambda _: lambda seen, remaining: [0] * len(remaining))
        pool = active.MaskedPool({0: 1, 1: 0}, 1)
        pool.reveal([0])
        with self.assertRaisesRegex(ValueError, "Repeated"):
            pool.reveal([0])
        with self.assertRaisesRegex(ValueError, "budget"):
            pool.reveal([1])

    def test_family_macro_and_failed_review_suppresses_overall_claim(self):
        rows = [dict(review=str(i), family=f, fixed=dict(recall=x), iterative=dict(recall=.5))
                for i, (f, x) in enumerate((("A", 0), ("B", 1), ("A", .5)))]
        full = active.summarize(rows)
        self.assertEqual(full["macro"], {"fixed": .625, "iterative": .5, "iterative_minus_fixed": -.125})
        part = active.summarize(rows + [dict(review="c", family="C", error="ValueError")])
        self.assertIsNone(part["macro"])
        self.assertEqual(part["coverage"], .75)

    def test_no_raw_data_access_before_verified_release(self):
        with TemporaryDirectory() as tmp, patch.object(active, "_recover") as recover:
            root = Path(tmp)
            with self.assertRaisesRegex(ValueError, "No trial seal"):
                active.run(root, root / "unread")
            (root / "locked.json").write_bytes(b"{}")
            with patch.object(active.release, "read_test", side_effect=ValueError("seal mismatch")) as verify:
                with self.assertRaisesRegex(ValueError, "seal mismatch"):
                    active.run(root, root / "unread")
                verify.assert_called_once_with(root.resolve())
            recover.assert_not_called()

    def test_restore_positions_before_tokenization(self):
        self.assertEqual(active.abstract({"beta": [3], "alpha": [1, 4]}), "alpha beta alpha")


def synthetic(base):
    """Create fourteen review archives, including two held-out families, locally."""
    raw = base / "raw"
    raw.mkdir()
    (base / "rankings").mkdir()
    (base / "PROTOCOL.md").write_text("synthetic", encoding="utf8")
    reviews, hashes = {}, {}
    groups = [f"g{i}-{kind}" for i in range(1, 5) for kind in ("gate", "audit", "feedback")] + ["test"] * 2
    for j, group in enumerate(groups, 1):
        key = f"fake-{j}"
        folder = raw / key
        folder.mkdir()
        works = []
        (folder / "metadata.json").write_bytes(b"{}")
        with (folder / "labels.csv").open("w", encoding="utf8", newline="") as f:
            out = csv.writer(f)
            out.writerow(["openalex_id", "label_included"])
            for i in range(109):
                uid = f"W{j}{i:03}"
                out.writerow([uid, int(i % 11 == 0)])
                index = {"synthetic": list(range(15)), f"class{i%7}": list(range(15, 21))}
                works.append(dict(id=uid, title="unpublished marker", open_access={"is_oa": True},
                                  abstract_inverted_index_cleaned=index))
        with ZipFile(folder / "works_test.zip", "w") as z:
            z.writestr("works.json", json.dumps(works))
        name, labels, stats = active.corpus.inventory(folder)
        info = dict(stats, status="use", group=group, family=name, drop=[], n=len(labels), positives=sum(labels.values()))
        reviews[name] = info
        _, hashes[name] = active.corpus.make_review((raw, name, info, base / "rankings"))
    (base / "corpus.json").write_text(json.dumps({"reviews": reviews}), encoding="utf8")
    (base / "rankings.json").write_text(json.dumps(hashes), encoding="utf8")

    def fake(*args, **kwargs):
        return json.dumps(dict(hypothesis="h", rationale="r", falsifier="f",
                               program=json.dumps(active.release.trials.sc.BASE)))

    with patch("sys.stdout", new=io.StringIO()):
        active.release.resume(base, fake, 2)
    # Raw development sources must never be needed by the active test evaluation.
    (raw / "fake-1" / "labels.csv").write_text("not a CSV", encoding="utf8")
    return raw


@unittest.skipUnless(find_spec("asreview") is not None, "Optional official ASReview environment")
class OfficialReference(unittest.TestCase):
    def test_official_stable_tie_order(self):
        docs = dict.fromkeys(["W2", "W10", "W3", "W4"], ("constant", {"index": [0]}))
        order = active.official(docs)({"W3": 1, "W4": 0}, ("W10", "W2"))
        self.assertEqual(order, ["W10", "W2"])

    def test_two_workers_real_algorithm_on_synthetic_sealed_fixtures(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            raw = synthetic(base)
            result = active.run(base, raw, 2)
            self.assertEqual(result["environment"]["packages"]["asreview"], "3.3")
            self.assertEqual(result["summary"]["coverage"], 1, result["results"])
            self.assertEqual({r["review"] for r in result["results"]}, {"fake-13", "fake-14"})
            self.assertNotIn("unpublished marker", json.dumps(result))
            for row in result["results"]:
                self.assertEqual(len(row["prefix"]), 10)
                self.assertEqual(row["total"], 9)
                for arm, size in (("fixed", [11]), ("iterative", [3, 3, 3, 2])):
                    self.assertEqual(row[arm]["warm"], [])
                    batches = row[arm]["batches"]
                    self.assertEqual(list(map(len, batches)), size)
                    self.assertEqual(len(set(row["prefix"] + sum(batches, []))), 21)
                self.assertEqual(row["fixed"]["batches"][0][:3], row["iterative"]["batches"][0])
