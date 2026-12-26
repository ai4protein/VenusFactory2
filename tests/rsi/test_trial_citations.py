"""No real citations or scores. Synthetic review IDs, titles and reference lists."""
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from scripts.evidence_lab import trial_citations as data


def paper(pid, title=None, source="MED"):
    return dict(id=str(pid), source=source, title=title if title is not None else f"Item {pid}")


def fixture(lengths):
    selected = [str(900 - i) for i in range(len(lengths))]
    docs = [paper(s, "review " + s) for s in selected]
    references = {s: [paper(10000 * (i + 1) + j) for j in range(n)]
                  for i, (s, n) in enumerate(zip(selected, lengths, strict=True))}
    return docs, selected, references


class TrialCitations(unittest.TestCase):
    def test_canonical_ids_and_global_exclusions(self):
        docs, selected, refs = fixture([30] * 6 + [0])
        docs.append(paper(66, "Outside Review"))
        refs[selected[0]].extend([
            paper("01"), paper(0), paper("２"), paper("abc"), paper(8, source="PMC"),
            paper(9, "!!!"), paper(10), paper(10), paper(11, "first"), paper(11, "second"),
            paper(12), paper(13, "Same Title"), paper(14, "same-title!"), paper(15, "Review 899"),
            paper(16, "outside review"), paper(66), paper(17), paper(18), paper(19), paper(20),
        ])
        refs[selected[-1]].extend([paper(12), paper(17, ""), paper(21, "item 18")])
        meta, groups, _, _, owner = data._prepare(docs, selected, refs, {10, 19, 20})
        self.assertEqual(meta["removed"], dict(noncanonical=5, no_title=2, repeated=2, prior=3,
                                              review_id=1, inconsistent=1, shared=3, alias=4,
                                              review_title=2, too_small=0, remainder=0))
        self.assertEqual(meta["candidates"], 180)
        self.assertEqual(meta["pool_sizes"], [[20]*9])
        self.assertEqual(groups[0][0], selected[:6])
        self.assertTrue(all(int(p) >= 10000 for p in owner))

    def test_filter_before_grouping_and_preserve_seed_order(self):
        docs, selected, refs = fixture([30, 29, 30, 32, 30, 31, 30, 37])
        meta, groups, *_ = data._prepare(docs, selected, refs, set())
        self.assertEqual((meta["topics"], meta["reviews"], meta["remainder"]), (1, 6, 1))
        self.assertEqual(meta["removed"]["too_small"], 29)
        self.assertEqual(meta["removed"]["remainder"], 37)
        self.assertEqual(groups[0][0], selected[:1] + selected[2:7])
        ids = [r["id"] for s in groups[0][0] for r in refs[s]]
        ids.sort(key=lambda p: sha256(("vf-trial-pool|" + p).encode()).digest())
        for j, pool in enumerate(groups[0][1]):
            self.assertEqual(pool, sorted(ids[j::9],
                                          key=lambda p: sha256(("vf-trial-tie|" + p).encode()).digest()))
        self.assertEqual(meta["pool_sizes"], [[21]*3 + [20]*6])
        for records in refs.values():
            records.reverse()
        self.assertEqual(data._prepare(docs, selected, refs, set())[1], groups)

    def test_same_title_with_prior_alias_and_conflicting_pmid(self):
        docs, selected, refs = fixture([30] * 6)
        refs[selected[1]].extend([paper(8, "item 10000"), paper(9, "item 10001"), paper(9, "other")])
        meta, groups, *_ = data._prepare(docs, selected, refs, {8})
        self.assertEqual(meta["removed"]["alias"], 2)
        self.assertEqual(meta["below_minimum"], 1)
        self.assertEqual(meta["remainder"], 5)
        self.assertEqual(groups, [])
        with self.assertRaises(ValueError):
            data._panel([], {}, {}, {})

    def test_all_methods_against_integer_reference(self):
        pool = list(map(str, range(1, 32)))
        titles = {s: ("sample " if int(s) % 3 else "abstract ") + str(int(s) % 5) for s in pool}
        owners = {s: "one" if int(s) % 2 else "two" for s in pool}
        query = "abstract 3"
        matrix = data.relish_corpus.ranks(query, [titles[p] for p in pool])
        expected = []
        for cols in [(1,), tuple(range(5)), (0,), (2,), (3,), (4,), *combinations(range(5), 2)]:
            ordered = sorted(range(len(pool)), key=lambda j: (
                -sum(10**9 // (60 + matrix[c][j]) for c in cols), j))
            expected.append(sum(1000 for j in ordered[:10] if owners[pool[j]] == "one"))
        self.assertEqual(data._scores(query, "one", pool, titles, owners), expected)
        self.assertEqual(data._scores(query, "two", pool, titles, owners), [10000-x for x in expected])
        self.assertEqual(data._scores(query, "absent", pool, titles, owners), [0]*16)

    def test_ties_follow_preassigned_order(self):
        pool = [str(i) for i in range(20, 0, -1)]
        owners = {s: "first" if i < 10 else "last" for i, s in enumerate(pool)}
        titles = {s: f"record {s}" for s in pool}
        self.assertEqual(data._scores("zzz", "first", pool, titles, owners), [10000]*16)
        self.assertEqual(data._scores("zzz", "last", pool, titles, owners), [0]*16)

    def test_offline_closed_and_synthetic_open(self):
        docs, selected, refs = fixture([30] * 12)
        cohort = dict(selected=selected)
        folder = Path("synthetic")
        with (patch.object(data.fetch, "Bibliography") as factory,
              patch.object(data.fetch, "prior", return_value=set()),
              patch.object(data.fetch, "select", return_value=cohort),
              patch.object(data.fetch, "read", return_value=cohort) as read):
            factory.return_value.reviews.return_value = [dict(items=docs)]
            factory.return_value.references.side_effect = refs.__getitem__
            with patch.object(data.relish_corpus, "ranks", side_effect=AssertionError("closed")):
                meta = data.build(folder)
                factory.assert_called_once_with(folder, online=False)
                read.assert_called_once_with(folder / "cohort.json")
                self.assertNotIn("rows", meta)
                with self.assertRaises(TypeError):
                    data.build(folder, score="false")
            panel = data.build(folder, score=True)
            self.assertEqual(panel["meta"], meta)
            self.assertEqual([r["topic"] for r in panel["rows"]], [1, 2])
            for row in panel["rows"]:
                self.assertEqual(len(row["reviews"]), 6)
                for review in row["reviews"]:
                    self.assertEqual(len(review), 9)
                    for pool in review:
                        self.assertEqual(len(pool), 16)
                        self.assertTrue(all(type(n) is int and 0 <= n <= 10000 and n % 1000 == 0
                                            for n in pool))
            read.return_value = dict(selected=list(reversed(selected)))
            with self.assertRaisesRegex(ValueError, "cohort"):
                data.build(folder)

    def test_missing_bibliography_or_duplicate_review_fails(self):
        docs, selected, refs = fixture([30] * 6)
        with self.assertRaises(ValueError):
            data._prepare(docs + [docs[0]], selected, refs, set())
        del refs[selected[2]]
        with self.assertRaises(ValueError):
            data._prepare(docs, selected, refs, set())

    def test_cache_lookup_pagination_and_integrity_without_network(self):
        docs, selected, refs = fixture([30] * 6)
        folder = Path("synthetic")
        cohort = dict(selected=selected)
        cache = {"cohort.json": cohort}

        def page(endpoint, params, items, hits, cursor=None):
            params = dict(**params, format="json", pageSize=1000)
            url = data.fetch.BASE + endpoint + "?" + urlencode(params)
            return dict(items=items, hits=hits, cursor=cursor, url=data.fetch.sha(url))

        for i, cursor in enumerate(("*", "second")):
            query = dict(query=data.fetch.QUERY, cursorMark=cursor, resultType="lite")
            cache[f"search-{i}.json"] = page("search", query, docs[i*3:i*3+3], 6, "second")
        for seed in selected:
            for i in (1, 2):
                cache[f"{seed}-{i}.json"] = page(f"MED/{seed}/references", dict(page=i),
                                                refs[seed][(i-1)*15:i*15], 30)
        with (patch.object(data.fetch, "urlopen", side_effect=AssertionError("network")),
              patch.object(data.fetch, "prior", return_value=set()),
              patch.object(data.fetch, "select", return_value=cohort),
              patch.object(data.fetch, "read", side_effect=lambda p: cache[p.name]),
              patch.object(data.relish_corpus, "ranks", side_effect=AssertionError("sealed"))):
            self.assertEqual(data.build(folder)["candidates"], 180)
            missing = cache[f"{selected[-1]}-2.json"]
            missing["items"] = []
            with self.assertRaisesRegex(ValueError, "Incomplete bibliography"):
                data.build(folder)
            missing["url"] = "changed"
            with self.assertRaisesRegex(ValueError, "identity"):
                data.build(folder)


if __name__ == "__main__":
    unittest.main()
