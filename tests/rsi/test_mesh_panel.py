"""Entirely synthetic pages and index identifiers. Never open a study cache."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import mesh_panel as mesh


def item(pid, **kw):
    row = dict(id=str(pid), title=f"Protein record {pid}", method="Manual",
               completed=2008 + int(pid) % 3, descriptors=[], qualified=[])
    return {**row, **kw}


def save(path, value):
    raw = (json.dumps(value, ensure_ascii=False) + "\n").encode("utf8")
    path.write_bytes(raw)
    return sha256(raw).hexdigest()


def expected(ids):
    def order(prefix, values):
        return sorted(values, key=lambda p: sha256(f"vf-index{prefix}|{p}".encode()).hexdigest())

    ids = order("", ids)
    groups = []
    for i in range(len(ids) // 204):
        block = ids[204*i:204*(i+1)]
        candidates = order("-pool", block[6:])
        groups.append((block[:6], [order("-tie", candidates[j::9]) for j in range(9)]))
    return groups


class MeshPanel(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.pages = self.root / "records"
        self.pages.mkdir()

    def prepare(self, rows, ids=(), titles=(), size=120):
        pages = {}
        for i in range(0, len(rows), size):
            name = f"{i // size:04d}.json"
            pages[name] = save(self.pages / name, rows[i:i+size])
        manifest = dict(pages=pages, total=len(rows))
        save(self.root / "records.json", manifest)
        save(self.root / "exclusions.json", dict(ids=list(ids), titles=list(titles)))
        return manifest

    def test_eligibility_complete_groups_and_collisions_before_filtering(self):
        rows = [item(i) for i in range(1, 410)]
        rows[0]["title"] = "ＰＲＯＴＥＩＮＳ—example 1"
        rows.extend([item(410, method="manual", completed=0), item(411, completed=2007),
                     item(412, completed=2011), item(413, title="proteinaceous"),
                     item(414, title=""), item(415), item(416), item(417, title="Protein-418"),
                     item(418, title="PROTEIN 418!"), item(419, title="protein record 420"),
                     item(420, method=""), item(421, title="protein record 415")])
        manifest = self.prepare(rows, ids=["415"], titles=["protein record 416"])
        meta, groups, queries, titles = mesh._inventory(self.root, manifest)
        self.assertEqual(meta["removed"], dict(nonmanual=2, year=2, keyword=2, prior_id=1,
                                              prior_title=1, alias=4, remainder=1))
        self.assertEqual((meta["eligible"], meta["reviews"], meta["candidates"]), (409, 12, 396))
        self.assertEqual(meta["pool_sizes"], [[22]*9]*2)
        self.assertEqual(groups, expected(map(str, range(1, 410))))
        self.assertEqual(len(queries.keys() | titles.keys()), 408)
        self.assertEqual((queries | titles)["1"], "proteins example 1")
        self.assertEqual(meta["assignment_sha256"], mesh.trial._digest(groups))
        self.prepare(rows[::-1], ids=["415"], titles=["protein record 416"])
        again = mesh.build(self.root)
        self.assertNotEqual(meta.pop("source_sha256"), again.pop("source_sha256"))
        self.assertEqual(meta, again)

    def test_inventory_sealed_and_label_independent(self):
        rows = [item(i, qualified=None) for i in range(1, 205)]
        self.prepare(rows)
        with (patch.object(mesh, "_labels", side_effect=AssertionError("closed")),
              patch.object(mesh.relish_corpus, "ranks", side_effect=AssertionError("closed"))):
            first = mesh.build(self.root)
            self.assertNotIn("rows", first)
            self.assertNotIn("strict", first)
            for invalid in ("False", 0, 1, None):
                with self.assertRaises(TypeError):
                    mesh.build(self.root, score=invalid)
        with self.assertRaisesRegex(ValueError, "index identifiers"):
            mesh.build(self.root, score=True)
        for row in rows:
            row.update(qualified=["x"], descriptors=[])
        self.prepare(rows)
        revised = mesh.build(self.root)
        self.assertNotEqual(first.pop("source_sha256"), revised.pop("source_sha256"))
        self.assertEqual(first, revised)

    def test_empty_sets_common_qualifier_and_shared_descriptor(self):
        rows = [item(i) for i in range(1, 409)]
        groups = expected([r["id"] for r in rows])
        seeds, pools = groups[0]
        for p in seeds[:2]:
            rows[int(p)-1]["qualified"] = ["a"]
        for p in seeds[2:4]:
            rows[int(p)-1]["descriptors"] = ["a", "b"]
        for pool in pools:
            for p in pool:
                rows[int(p)-1]["descriptors"] = ["a", "b"]
                rows[int(p)-1]["qualified"] = ["a"]
        self.prepare(rows)
        with patch.object(mesh.relish_corpus, "ranks", wraps=mesh.relish_corpus.ranks) as ranks:
            panel = mesh.build(self.root, score=True)
            self.assertEqual(ranks.call_count, 2 * 6 * 9)
        self.assertEqual(panel["meta"], mesh.build(self.root))
        full, empty = [[10000]*16]*9, [[0]*16]*9
        self.assertEqual(panel["rows"], [dict(topic=1, reviews=[full]*4 + [empty]*2),
                                         dict(topic=2, reviews=[empty]*6)])
        self.assertEqual(panel["strict"], [dict(topic=1, reviews=[empty]*2 + [full]*2 + [empty]*2),
                                           dict(topic=2, reviews=[empty]*6)])

    def test_integer_method_agreement_and_ties(self):
        pool = list(map(str, range(22, 0, -1)))
        titles = {p: ("study " if int(p) % 2 else "survey ") + str(int(p) % 5) for p in pool}
        query = "study 3"
        tops = list(mesh._top_ten(query, pool, titles))
        self.assertEqual(len(tops), 16)
        # Check each membership bit independently against the citation ranking.
        for pid in pool:
            reference = mesh.trial._scores(query, pid, pool, titles, {p: p for p in pool})
            self.assertEqual([1000 * (pid in top) for top in tops], reference)
        self.assertEqual(list(mesh._top_ten("zzz", pool, titles)), [pool[:10]]*16)
        labels = {p: ({"x"}, set()) if i % 2 else (set(), set()) for i, p in enumerate(pool)}
        labels["q"] = ({"x"}, {"x"})
        rows, strict = mesh._panel([(["q"], [pool])], {"q": "zzz"}, titles, labels)
        self.assertEqual(rows[0]["reviews"], [[[5000]*16]])
        self.assertEqual(strict[0]["reviews"], [[[0]*16]])

    def test_page_digests_total_and_repeated_ids(self):
        rows = [item(1), item(2)]
        manifest = self.prepare(rows, size=1)
        self.assertEqual(mesh.build(self.root)["topics"], 0)
        with self.assertRaisesRegex(ValueError, "No complete"):
            mesh.build(self.root, score=True)
        save(self.root / "records.json", {**manifest, "total": 3})
        with self.assertRaisesRegex(ValueError, "total"):
            mesh.build(self.root)
        save(self.root / "records.json", manifest)
        save(self.pages / "0001.json", [item(2, qualified=["other"])])
        with self.assertRaisesRegex(ValueError, "digest"):
            mesh.build(self.root)
        self.prepare([item(1), item(1, method="other")], size=1)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            mesh.build(self.root)
        self.prepare(rows, size=1)
        (self.pages / "0001.json").rename(self.pages / "0002.json")
        with self.assertRaisesRegex(ValueError, "inventory"):
            mesh.build(self.root)
        save(self.pages / "0001.json", [item(2)])
        with self.assertRaisesRegex(ValueError, "inventory"):
            mesh.build(self.root)

    def test_invalid_ids_schema_and_exclusions(self):
        for pid in ["01", "0", "１", "abc", 2, None]:
            self.prepare([{**item(1), "id": pid}])
            with self.assertRaisesRegex(ValueError, "Malformed"):
                mesh.build(self.root)
        for ids, titles in [(["2", "1"], []), (["3", "3"], []), (["0"], []),
                            ([], ["Not-Normal"]), ([], ["one", "one"])]:
            self.prepare([item(1)], ids=ids, titles=titles)
            with self.assertRaisesRegex(ValueError, "exclusions"):
                mesh.build(self.root)
        self.prepare([item(1, extra="text")])
        with self.assertRaisesRegex(ValueError, "Malformed"):
            mesh.build(self.root)
        (self.root / "records.json").write_bytes(b'{"pages":{},"pages":{},"total":1}')
        with self.assertRaisesRegex(ValueError, "Duplicate JSON"):
            mesh.build(self.root)


if __name__ == "__main__":
    unittest.main()
