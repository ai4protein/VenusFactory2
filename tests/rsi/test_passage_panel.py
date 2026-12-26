"""Synthetic passage rosters only. No network, external archives or model calls."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import passage_panel as panel


def write(path, value):
    raw = value if isinstance(value, bytes) else json.dumps(value).encode()
    path.write_bytes(raw)
    return sha256(raw).hexdigest()


def pools(first):
    def ordered(ids, salt):
        return sorted(ids, key=lambda p: sha256(f"vf-span-{salt}|{p}".encode()).hexdigest())
    ids = ordered(map(str, range(first, first+108)), "pool")
    return [ordered(ids[j::9], "tie") for j in range(9)]


class PassagePanel(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "passage-validation"
        self.prior = Path(tmp.name) / "expert-validation"
        (self.folder / "titles").mkdir(parents=True)
        (self.prior / "records").mkdir(parents=True)
        self.prepare_history()
        self.sources = {}
        for split, topic, first in (("train", 160, 1), ("test", 200, 201)):
            source, questions = panel.SOURCES[split]
            self.sources[questions] = write(
                self.folder / questions,
                f"<{topic}>Qu\xe9ry?\n<{topic+1}>unused\n".encode("cp1252"))
            extra = "7 " if split == "train" else ""
            ids = range(1, 120) if split == "train" else [*range(201, 311), 114, 119]
            shared = 114 if split == "train" else 309
            records = [f"{topic} {p} 0 1 {extra}OTHER" for p in ids]
            records.append(f"{topic+1} {shared} 0 4 {extra}OTHER")
            if split == "train":
                for pid in (118, 119):
                    records.append(f"161 {pid} 0 5 1 OTHER")
                    records.remove(f"160 {pid} 0 1 7 OTHER")
            first_pool = pools(first)[0]
            for k, verdict in enumerate(("POSSIBLY", "DEFINITELY", "RELEVANT")):
                pid = first_pool[k]
                records.extend([f"{topic}\t{pid} 2 3 {extra}{verdict}",
                                f"{topic} {pid} 4 7 {extra}OTHER"])
            self.sources[source] = write(self.folder / source, ("# ignored\n\n"+"\n".join(records)).encode())
        pin = patch.object(panel, "HASHES", self.sources)
        pin.start()
        self.addCleanup(pin.stop)
        self.requested = sorted(set(range(1, 120)) - {109, 114, 116} |
                                (set(range(201, 311)) - {309}))
        self.titles = {str(i): f"Record {i}" for i in self.requested if i != 112}
        self.titles.update({"110": "Past---Article", "111": "OLD index", "113": "...",
                            "115": "Cross match", "310": "cross-MATCH", "117": "Record 118"})
        self.pages = {}
        for i in range(0, len(self.requested), 150):
            name = f"{i//150:04d}.json"
            data = {str(pid): self.titles[str(pid)] for pid in self.requested[i:i+150]
                    if str(pid) in self.titles}
            self.pages[name] = write(self.folder / "titles" / name, data)
        write(self.folder / "pages.json", self.pages)

    def prepare_history(self):
        prior = dict(ids=["109"], titles=["past article"])
        ids = ["116"]
        page = [dict(id="116", title="Old index", method="other", completed=1994,
                     descriptors=[], qualified=[])]
        digest = write(self.prior / "records/0000.json", page)
        manifest = dict(total=1, pages={"0000.json": digest})
        fields = dict(exclusions=prior, identifiers=ids, records=manifest)
        for name, obj in fields.items():
            write(self.prior / (name+".json"), obj)
        fields["union"] = ["109", "116"]
        pin = patch.object(panel, "HISTORY", {k: panel._digest(v) for k, v in fields.items()})
        pin.start()
        self.addCleanup(pin.stop)

    def test_inventory_never_scores_or_releases_text(self):
        with (patch.object(panel, "_relevance", side_effect=AssertionError),
              patch.object(panel, "_scores", side_effect=AssertionError)):
            meta = panel.build(self.folder)
        self.assertEqual(meta["train"]["removed"],
                         dict(history=2, previous_year=0, shared=2, missing=2,
                              prior_title=2, alias=3, small_pool=1))
        self.assertEqual(meta["test"]["removed"],
                         dict(history=0, previous_year=2, shared=2, missing=0,
                              prior_title=0, alias=1, small_pool=0))
        self.assertEqual(meta["history"]["ids"], 2)
        for split, topic in (("train", 160), ("test", 200)):
            self.assertEqual(meta[split]["retained_topics"], [topic])
            self.assertEqual(meta[split]["candidates"], 108)
            self.assertEqual(meta[split]["pool_sizes"][str(topic)], [12]*9)
        self.assertEqual(meta["assignment_sha256"],
                         panel._digest({"train": {160: pools(1)}, "test": {200: pools(201)}}))
        result = panel.build(self.folder, score=True)
        self.assertEqual(result["meta"], meta)
        for text in ("Record 1", "record 1", "quéry", "POSSIBLY", "RELEVANT"):
            self.assertNotIn(text, json.dumps(result, ensure_ascii=False))

    def test_any_positive_once_and_protocol_specific_classification(self):
        result = panel.build(self.folder, score=True)
        for split, expected in (("train", 2000), ("test", 1000)):
            values = result[split][0]["pools"]
            self.assertEqual(len(values), 9)
            self.assertEqual(values[0][0], expected)
            self.assertEqual(values[1:], [[0]*16]*8)
            self.assertEqual(len(values[0]), 16)
            self.assertTrue(all(0 <= x <= expected and x % 1000 == 0 for x in values[0]))

    def test_ranking_matches_existing_fusion_and_arbitrary_pool_sizes(self):
        ids = list(map(str, range(1, 23)))
        titles = {pid: f"word {int(pid)%4} record {pid}" for pid in ids}
        hits = set(ids[::3])
        top = panel.mesh._top_ten("word 1", ids, titles)
        expected = [1000*len(set(x) & hits) for x in top]
        self.assertEqual(panel._scores("word 1", ids, titles, hits), expected)
        self.assertEqual(panel._scores("x", ids[:13], titles, set(ids)), [10000]*16)

    def test_exclude_whole_undersized_topic(self):
        doc = self.folder / "titles/0000.json"
        values = json.loads(doc.read_bytes())
        del values["1"]
        self.pages[doc.name] = write(doc, values)
        write(self.folder / "pages.json", self.pages)
        info = panel.build(self.folder)["train"]
        self.assertEqual(info["topics"], 0)
        self.assertEqual(info["pool_sizes"]["160"], [12]*8+[11])
        self.assertEqual(info["removed"]["small_pool"], 108)
        with self.assertRaisesRegex(ValueError, "No retained"):
            panel.build(self.folder, score=True)

    def test_only_explicit_scoring_can_parse_assessments(self):
        name = panel.SOURCES["train"][0]
        path = self.folder / name
        self.sources[name] = write(path, path.read_bytes()+b"\n160 1 ignored")
        self.assertEqual(panel.build(self.folder)["train"]["candidates"], 108)
        with self.assertRaisesRegex(ValueError, "assessment field"):
            panel.build(self.folder, score=True)
        with self.assertRaises(TypeError):
            panel.build(self.folder, score=1)

    def test_integrity_checks_for_pinned_sources_and_history(self):
        path = self.folder / panel.SOURCES["train"][0]
        original = path.read_bytes()
        write(path, original+b"\n")
        with self.assertRaisesRegex(ValueError, "Source digest"):
            panel.build(self.folder)
        write(path, original)
        write(self.prior / "identifiers.json", ["999"])
        with self.assertRaisesRegex(ValueError, "Prior inventory"):
            panel.build(self.folder)
        write(self.prior / "identifiers.json", ["116"])
        write(self.prior / "records/0000.json", [])
        with self.assertRaisesRegex(ValueError, "page digest"):
            panel.build(self.folder)

    def test_refuse_wrong_title_page_even_when_manifest_is_rehashed(self):
        doc = self.folder / "titles/0000.json"
        data = json.loads(doc.read_bytes())
        data["308"] = "wrong page"
        digest = write(doc, data)
        with self.assertRaisesRegex(ValueError, "page digest"):
            panel.build(self.folder)
        self.pages[doc.name] = digest
        write(self.folder / "pages.json", self.pages)
        with self.assertRaisesRegex(ValueError, "membership"):
            panel.build(self.folder)
        self.pages[doc.name] = write(doc, b'{"1":"record","1":"other"}')
        write(self.folder / "pages.json", self.pages)
        with self.assertRaisesRegex(ValueError, "Duplicate JSON"):
            panel.build(self.folder)
        write(self.folder / "titles/0002.json", {})
        with self.assertRaisesRegex(ValueError, "page inventory"):
            panel.build(self.folder)


if __name__ == "__main__":
    unittest.main()
