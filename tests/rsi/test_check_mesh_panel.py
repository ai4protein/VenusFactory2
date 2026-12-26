"""Independent checks on fabricated metadata pages and synthetic descriptor codes."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.evidence_lab import check_mesh_panel as check


def article(i, **updates):
    base = dict(id=str(i), title=f"Protein record {i} category_{i%17}", method="Manual", completed=2008+i%3,
                descriptors=[] if i % 5 == 0 else [f"d{i%7}"], qualified=[f"q{i%3}"])
    return dict(base, **updates)


def save(path, obj):
    data = (json.dumps(obj, sort_keys=True, ensure_ascii=False)+"\n").encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return sha256(data).hexdigest()


def write_source(folder):
    rows = [article(i) for i in range(1, 412)]
    rows += [article(412, method=""), article(413, completed=2011),
             article(414, title="multiprotein synthetic"), article(415), article(416),
             article(417, title="Proteins — duplicate"), article(418, title="PROTEINS_duplicate"),
             article(419, title="protein ALIAS"), article(420, title="protein_alias", method="other")]
    hashed = {}
    for j, offset in enumerate(range(0, len(rows), 120)):
        name = f"{j:04d}.json"
        hashed[name] = save(folder/"records"/name, rows[offset:offset+120])
    save(folder/"records.json", dict(pages=hashed, total=len(rows)))
    save(folder/"exclusions.json", dict(ids=["415"], titles=["protein record 416 category 8"]))


class Panel(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        self.base = self.folder/"archive"
        write_source(self.folder)

    def test_selection_excludes_aliases_before_assignment(self):
        manifest, data = check.records(self.folder)
        omit = check.exclusions(self.folder)
        inventory, groups, queries, papers = check.assignment(manifest, data, omit)
        self.assertEqual(inventory["removed"], dict(nonmanual=2, year=1, keyword=1, prior_id=1,
                                                    prior_title=1, alias=3, remainder=3))
        self.assertEqual(inventory["eligible"], 411)
        self.assertEqual(inventory["pool_sizes"], [[22]*9]*2)
        self.assertEqual(len(queries), 12)
        self.assertEqual(len(papers), 396)
        self.assertTrue(queries.keys().isdisjoint(papers))
        order = sorted(map(str, range(1, 412)), key=lambda x: sha256(("vf-index|"+x).encode()).digest())
        self.assertEqual(groups[0][0], order[:6])
        self.assertEqual(groups[1][0], order[204:210])
        self.assertEqual(set(queries) | set(papers), set(order[:408]))
        # Selection has no access to label values or their cardinalities.
        blank = {key: dict(row, descriptors=None, qualified=None) for key, row in reversed(list(data.items()))}
        self.assertEqual(check.assignment(manifest, blank, omit), (inventory, groups, queries, papers))

    def test_empty_major_sets_and_cross_field_overlap(self):
        pool = [str(i) for i in range(22)]
        names = {k: "protein" for k in pool}
        narrow = {k: set() for k in [*pool, "seed"]}
        broad = deepcopy(narrow)
        self.assertEqual(check.scores("protein", "seed", pool, names, broad, narrow),
                         dict(rows=[0]*16, strict=[0]*16))
        narrow["seed"] = {"a"}
        broad["seed"] = {"a", "b"}
        # All titles tie. Only indices 0..9 count. An overlap on two identifiers
        # contributes one hit, and a qualifier alone counts only in the broad panel.
        narrow["0"] = broad["0"] = {"a", "b"}
        narrow["1"] = broad["1"] = {"b"}
        broad["9"] = {"a"}
        broad["10"] = narrow["10"] = {"a"}
        self.assertEqual(check.scores("protein", "seed", pool, names, broad, narrow),
                         dict(rows=[3000]*16, strict=[1000]*16))

    def test_page_hash_coverage_and_identifier_integrity(self):
        manifest = check.read(self.folder/"records.json")
        first = self.folder/"records/0000.json"
        rows = check.read(first)
        first.write_bytes(first.read_bytes()+b" ")
        with self.assertRaisesRegex(ValueError, "hash"):
            check.records(self.folder)
        rows[0]["id"] = "121"
        manifest["pages"]["0000.json"] = save(first, rows)
        save(self.folder/"records.json", manifest)
        with self.assertRaisesRegex(ValueError, "Duplicate PMID"):
            check.records(self.folder)
        rows[0]["id"] = "1"
        manifest["pages"]["0000.json"] = save(first, rows)
        manifest["total"] += 1
        save(self.folder/"records.json", manifest)
        with self.assertRaisesRegex(ValueError, "count"):
            check.records(self.folder)
        save(self.folder/"records/0999.json", [])
        with self.assertRaisesRegex(ValueError, "coverage"):
            check.records(self.folder)

    def test_exclusions_and_duplicate_keys(self):
        for ids, titles in ((["2", "10"], []), (["1", "1"], []), (["01"], []), ([], [" Protein!"])):
            save(self.folder/"exclusions.json", dict(ids=ids, titles=titles))
            with self.assertRaises(ValueError):
                check.exclusions(self.folder)
        (self.folder/"records.json").write_bytes(b'{"pages":{},"pages":{},"total":0}')
        with self.assertRaisesRegex(ValueError, "Duplicate JSON"):
            check.records(self.folder)

    def test_synthetic_panel_and_tampering(self):
        # Only the fixture generator uses the implementation under test.
        from scripts.evidence_lab import mesh_panel

        panel = mesh_panel.build(self.folder, score=True)
        save(self.base/"inventory.json", panel["meta"])
        save(self.base/"panel.json", panel)
        report = check.verify(self.folder, self.base)
        self.assertEqual(report["scores"], 2*2*6*9*16)
        self.assertEqual(report["groups"], 2)
        self.assertEqual(report["disagreements"], 0)
        self.assertNotEqual(panel["rows"], panel["strict"])
        for endpoint in ("rows", "strict"):
            changed = deepcopy(panel)
            changed[endpoint][1]["reviews"][5][8][15] = False
            save(self.base/"panel.json", changed)
            with self.assertRaisesRegex(ValueError, endpoint+" group 2"):
                check.verify(self.folder, self.base)
        save(self.base/"panel.json", panel)
        save(self.folder/"exclusions.json", dict(ids=["415", "9999999"], titles=["protein record 416 category 8"]))
        with self.assertRaisesRegex(ValueError, "Inventory"):
            check.verify(self.folder, self.base)


if __name__ == "__main__":
    unittest.main()
