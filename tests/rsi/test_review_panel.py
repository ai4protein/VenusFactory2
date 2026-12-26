"""Checks on the two external bibliographic panel constructors."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from scripts.evidence_lab import fetch_review_index as fetch, review_panel as panel

api = fetch.api


def save(folder, name, data):
    api.save(folder / name, api.encoded(data))


class PanelTests(TestCase):
    def test_reference_has_no_evaluation_votes(self):
        ids = panel.mesh._ordered(map(str, range(1, 1600)), "vf-review-triage-order")
        rows = [(p, "paper "+p, int(i < 6)) for i, p in enumerate(ids)]
        v = panel.curation(rows)
        self.assertEqual(v["meta"]["remainder"], 3)
        self.assertEqual(v["meta"]["groups"], 2)
        self.assertEqual(v["meta"]["positives"], 0)
        self.assertEqual(v["rows"][0]["reviews"], [[[0]*16]*9]*6)
        rows[1200:] = [(p, t, 1) for p, t, _ in rows[1200:]]
        w = panel.curation(rows)
        self.assertEqual(w["rows"][1]["reviews"], [[[10000]*16]*9]*6)
        self.assertEqual(v["meta"]["assignment"], w["meta"]["assignment"])
        self.assertNotEqual(v["meta"]["records"], w["meta"]["records"])
        with self.assertRaises(ValueError):
            panel.curation(rows[::-1])
        with self.assertRaises(ValueError):
            panel.curation(rows+rows[-1:])

    def test_index_membership_and_exclusions(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder/"records").mkdir()
            data = [dict(id=str(i), title=f"Protein {i}", completed=2011, method="Manual",
                         descriptors=[], qualified=["A"]) for i in range(1, 420)]
            data[1]["title"] = data[0]["title"]
            data[2]["completed"] = 2008
            data[3]["method"] = "Automatic"
            data[4]["title"] = "Devoid of keyword"
            raw = api.encoded(data)
            api.save(folder/"records"/"0000.json", raw)
            save(folder, "records.json", dict(pages={"0000.json": sha256(raw).hexdigest()}, total=len(data)))
            save(folder, "identifiers.json", [r["id"] for r in data])
            w = panel.index(folder, {"6"}, {"protein 7"})
            self.assertEqual(w["meta"]["removed"],
                             dict(nonmanual=1, keyword=1, year=1, prior_id=1, prior_title=1, alias=2, remainder=4))
            self.assertEqual(w["meta"]["groups"], 2)
            self.assertEqual(w["rows"][0]["reviews"], [[[10000]*16]*9]*6)
            (folder/"records"/"0000.json").write_bytes(raw+b" ")
            with self.assertRaises(ValueError):
                panel.index(folder, set(), set())

    def test_quarters_cannot_silently_change_annual_count(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            for i, stamp in enumerate(api.QUARTERS, 1):
                period = stamp.replace("2008", "2009")
                save(folder, period[:7].replace("/", "-")+".json", dict(period=period, ids=[str(i)], total=1))
            save(folder, "2009.json", dict(period="2009", ids=[], total=5))
            with patch.object(api, "fetch", side_effect=AssertionError), self.assertRaises(ValueError):
                fetch.identity(folder)
            self.assertFalse((folder/"identifiers.json").exists())
