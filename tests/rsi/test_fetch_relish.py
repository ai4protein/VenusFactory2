"""Offline checks for the local bibliographic metadata cache."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.evidence_lab import fetch_relish as archive


class MetadataTests(unittest.TestCase):
    def test_partial_page(self):
        rows = [dict(id="31", source="MED", title="Study A"), dict(id="32", source="MED")]
        data = dict(hitCount=2, resultList=dict(result=rows))
        self.assertEqual(archive.parse(data, ["31", "32", "33"]), {"31": "Study A", "32": ""})
        for bad in (dict(data, hitCount=4), dict(data, resultList=dict(result=rows[:1]*2))):
            with self.assertRaises(ValueError):
                archive.parse(bad, ["31", "32"])
        for key, value in (("id", "404"), ("source", "other"), ("title", ["array"])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                archive.parse(dict(hitCount=1, resultList=dict(result=[dict(rows[0], **{key: value})])),
                              ["31", "32"])

    def test_cached_titles(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(archive, "urlopen") as open_url:
            folder = Path(tmp)
            with self.assertRaises(FileNotFoundError):
                archive.pages(folder, ["22", "11"])
            cache = folder/"metadata"
            cache.mkdir()
            key = archive.sha256(b"11,22").hexdigest()
            page = cache/(key+".json")
            for titles in ({"11": []}, {"12": "Study B"}, {"11": "Study A"}):
                page.write_text(json.dumps(dict(requested=["11","22"], titles=titles)), encoding="utf8")
                if titles == {"11": "Study A"}:
                    self.assertEqual(archive.pages(folder, ["22","11","11"]), titles)
                else:
                    with self.assertRaises(ValueError):
                        archive.pages(folder, ["22","11"])
                with self.assertRaises(ValueError):
                    archive.read_page(page, ["22","11"])
            open_url.assert_not_called()
