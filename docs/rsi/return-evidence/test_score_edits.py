"""Joint check of compressed paths, record order, score tables and public inference."""
from copy import deepcopy
from itertools import combinations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from archive_client import put, sha
import score_edits as grade
from test_assessment_inputs import actors, dummy, studies

reader = grade.public
files = grade.archive


def setup():
    records = actors()
    submitted = {(v["block"], v["arm"]): v["edits"] for v in records[-1]}
    descriptors = []
    for b in range(12):
        for edit in (1, 2):
            for x, y in combinations(grade.NAMES, 2):
                gap = grade.source.enrollment.difference(submitted[b, x][edit - 1], submitted[b, y][edit - 1])
                descriptors.append(dict(block=b, edit=edit, left=x, right=y, examples=0, same_request=True,
                                        same_other_fields=True, outputs=gap))
    spec = dict(possible=False, pairs=descriptors)
    return records, spec


class Archive(unittest.TestCase):
    def test_bad_cell(self):
        panel = grade.source.frames(studies())["keyword"][1]
        array = np.arange(12 * 48 * 60, dtype="int64").reshape(12, 48, 60) % 641 - 320
        raw = reader.encode(panel, array)
        study, recovered = reader.decode(raw, "keyword")
        self.assertEqual(panel, study)
        np.testing.assert_array_equal(recovered, array)
        for altered in (dict(raw, unit=16), dict(raw, digest="f" * 64), dict(raw, differences=""),
                        dict(raw, shape=(12, 59, 60)), dict(raw, comparisons=raw["comparisons"][::-1])):
            with self.assertRaises(ValueError):
                reader.decode(altered, "keyword")

    def test_complete(self):
        records, assigned = setup()
        panels = grade.source.frames(studies())
        inputs, masks = dummy()
        with TemporaryDirectory() as folder, patch.object(files, "folder", return_value=Path(folder).resolve()):
            def sink(n, blob, raw):
                return put(files.location(n), blob)
            stream = files.generate(records, inputs, 3)
            seal, base = files.join(records, panels, stream, sink)
            self.assertEqual(seal["cells"], 1152)
            self.assertEqual(sum(1 for _ in files.restore(seal)), 96)
            changed = deepcopy(seal)
            changed["chunks"][0]["content"] = "0" * 64
            with self.assertRaises(ValueError):
                list(files.restore(changed))
            archive, outcome = grade.summaries(panels, masks, files.restore(seal), assigned, base["endpoints"])
            self.assertFalse(outcome["sustained"])
            self.assertFalse(outcome["system"])
            detail = json.loads(archive["changes.json"])
            report = json.loads(archive["estimates.json"])
            data = {name: json.loads(archive[file]) for name, file in reader.CELLS.items()}
            reader.verify(report, detail, data, base["endpoints"])
            self.assertEqual(archive["decisions.csv"], reader.decisions(detail))
            self.assertEqual(archive["means.csv"], reader.means(detail))
            self.assertEqual(archive["contrasts.csv"], reader.effects(report["panels"]))
            self.assertEqual(archive["contrasts.csv"].count(b"\n"), 121)
            self.assertEqual(archive["decisions.csv"].count(b"\n"), 217)
            self.assertEqual(len({sha(v) for v in archive.values()}), 7)
            for group in detail.values():
                self.assertEqual(len(group["matched_inputs"]), 864)
                self.assertEqual(sum(group["counts"].values()), 48)
                self.assertGreater(group["counts"]["0"], 0)
                self.assertGreater(group["counts"]["80"], 0)
            changed = deepcopy(report)
            changed["panels"][0]["tests"][0]["estimate"] += 0.01
            with self.assertRaises(ValueError):
                reader.verify(changed, detail, data, base["endpoints"])


if __name__ == "__main__":
    unittest.main()
