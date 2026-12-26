"""Synthetic title collections only. All external page access is mocked."""
from hashlib import sha256
from pathlib import Path
import unittest
from unittest.mock import patch

from scripts.evidence_lab import trec_inventory as data


class TrecInventory(unittest.TestCase):
    def test_pre_cache_scope_and_history(self):
        pairs = data._pairs(b"110 0 7 ?\n111 0 7 ?\n110 0 8 ?\n110 0 9 ?\n"
                            b"100 0 9 ?\n135 0 6 ?\n139 0 10 ?\n140 0 11 ?\n")
        topics, outside, meta = data._select(pairs, {8})
        self.assertEqual(len(topics), 29)
        self.assertNotIn(135, topics)
        self.assertEqual(topics[110], ["9"])
        self.assertEqual(topics[139], ["10"])
        self.assertEqual(outside, {"9", "6", "11"})
        self.assertEqual((meta["earlier"], meta["shared"], meta["requested"]), (1, 2, 2))
        with self.assertRaises(ValueError):
            data._pairs(b"110 0 7 ?\n110 0 7 !")
        with self.assertRaises(ValueError):
            data._pairs(b"110 0 007 ?")

    def test_prior_union_checks_both_digests(self):
        source = data.relish_exclusions
        rows = [dict(pmid="3", response={"a": ["4"], "b": [5]})]
        with (patch.object(source, "_previous", return_value={"old": {1, 2}}),
              patch.object(data.fetch_relish, "load", return_value=rows),
              patch.object(source, "PRIOR_SHA256", source._digest({1, 2})),
              patch.object(source, "RELISH_IDS_SHA256", source._digest({3, 4, 5}))):
            self.assertEqual(data._exclude(Path("trec05"), Path(".")), set(range(1, 6)))
            with patch.object(source, "PRIOR_SHA256", "changed"), self.assertRaises(ValueError):
                data._exclude(Path("trec05"), Path("."))
            rows[0]["response"]["b"].append(6)
            with self.assertRaises(ValueError):
                data._exclude(Path("trec05"), Path("."))

    def test_global_normalized_title_exclusions_and_threshold(self):
        ids = [str(i) for i in range(1, 360)]
        topics = {110: ids[:180] + ["a", "b", "c", "d", "e", "f"],
                  111: ids[180:] + ["g"]}
        articles = {p: "title " + p for p in ids}
        articles.update(a="Repeat", b="REPEAT!", c="Cross case", d="!", e="outside",
                        g="cross-case")
        retained, _, meta = data._prepare(topics, {"e"}, articles, {"requested": 366})
        self.assertEqual(list(retained), [110])
        self.assertEqual(meta["removed"], dict(shared_outside=1, no_title=2,
                                              repeated_title=4, small_pool=179))
        self.assertEqual(meta["pool_sizes"]["110"], [20] * 9)
        self.assertEqual(meta["pool_sizes"]["111"], [20] * 8 + [19])
        self.assertEqual(meta["candidates"], 180)

    def test_round_robin_and_distinct_tie_salt(self):
        ids = list(map(str, range(1, 186)))
        def key(p):
            return sha256(f"vf-period|110|{p}".encode()).hexdigest()

        def tie(p):
            return sha256(f"vf-withdraw|110|{p}".encode()).hexdigest()

        expected = sorted(ids, key=key)
        pools = data._periods(110, list(reversed(ids)))
        self.assertEqual([len(g) for g in pools], [21] * 5 + [20] * 4)
        for i, pool in enumerate(pools):
            self.assertEqual(pool, sorted(expected[i::9], key=tie))
        self.assertEqual(sorted(p for g in pools for p in g), sorted(ids))

    def test_closed_inventory_and_open_synthetic_scores(self):
        ids = [str(i) for i in range(1, 181)]
        topics = {110: ids}
        titles = {p: f"Catalog {p}" for p in ids}
        raw = "".join(f"110 0 {p} {int(p) % 3}\n" for p in ids).encode()
        narrative = "".join(f"<{i}>ZZZZ\n" for i in range(100, 150)).encode()
        sources = {data.NARRATIVE: narrative, data.QRELS: raw}
        root, history = Path("trec05"), Path(".")
        with (patch.object(data, "_source", side_effect=lambda _, k: sources[k]) as reader,
              patch.object(data, "_inventory", return_value=(topics, set(), {"requested": 180})),
              patch.object(data.fetch_relish, "pages", return_value=titles) as pages,
              patch.object(data.relish_corpus, "ranks", wraps=data.relish_corpus.ranks) as ranked):
            with patch.object(data, "_ratings", side_effect=AssertionError("closed")):
                self.assertEqual(data.roster(root, history), topics)
                pages.assert_not_called()
                meta = data.build(root, history)
                pages.assert_called_once_with(root, set(ids), online=False)
                reader.assert_called_once_with(root, data.NARRATIVE)
                ranked.assert_not_called()
                with self.assertRaises(TypeError):
                    data.build(root, history, score="false")
                with self.assertRaisesRegex(ValueError, "inventory or period"):
                    data.build(root, history, score=True)
            with (patch.object(data, "TITLES_SHA256", meta["titles_sha256"]),
                  patch.object(data, "ASSIGNMENT_SHA256", meta["assignment_sha256"])):
                panel = data.build(root, history, score=True)
            self.assertEqual(panel["meta"], meta)
            self.assertEqual(ranked.call_count, 9)
            self.assertEqual([row["topic"] for row in panel["rows"]], [110])
            for pool, group in zip(data._periods(110, ids), panel["rows"][0]["pools"], strict=True):
                for pos, (p, row) in enumerate(zip(pool, group, strict=True), 1):
                    value = int(p) % 3
                    self.assertEqual(row, [pos] * 5 + [5000*value, 10000*int(value == 2)])
                    self.assertTrue(all(type(x) is int for x in row))

    def test_changed_files_invalid_assessments_and_missing_pages_fail(self):
        with patch.object(Path, "read_bytes", return_value=b"changed"), self.assertRaises(ValueError):
            data._source(Path("."), data.QRELS)
        for row in (b"", b"110 0 1 3", b"110 0 1 1\n110 0 1 0"):
            with self.assertRaises(ValueError):
                data._ratings(row, {(110, "1")})
        with (patch.object(data, "_inventory", return_value=({110: ["1"]}, set(), {})),
              patch.object(data, "_source", return_value=b""),
              patch.object(data, "_queries", return_value={}),
              patch.object(data.fetch_relish, "pages", side_effect=FileNotFoundError),
              self.assertRaises(FileNotFoundError)):
            data.build(Path("."), Path("."))


if __name__ == "__main__":
    unittest.main()
