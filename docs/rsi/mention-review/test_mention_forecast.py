"""Projection equality, changed rows and per-process file guards on invented data."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import mention_forecast as f
import mention_split
from test_policies import slots
from test_records import synthetic
import records


class Forecast(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.file = self.root/"predictions.local"

    def test_missing_changed_and_extra_row(self):
        rows = [b"b"*1200+b"\n", b"x"*1100+b"\n"]
        check = f.freeze(rows, self.file, True)
        self.assertEqual(check["decisions"], 306)
        f.confirm(check, self.file)
        with self.assertRaises(FileExistsError):
            f.freeze(rows, self.file, True)
        for altered in (list(reversed(rows)), rows[:1], rows+[rows[-1]]):
            with self.assertRaises(ValueError):
                f.freeze(altered, self.file, False)
        self.assertEqual(f.freeze(rows, self.file, False), check)
        with self.file.open("ab") as stream:
            stream.write(rows[0])
        with self.assertRaises(ValueError):
            f.confirm(check, self.file)

    def test_stream_preserves_corpus_order_and_trace(self):
        papers = [synthetic(str(90+i), "train", i+1, False) for i in range(4)]
        papers += [synthetic(str(34+i), "test", 7, i % 2 == 0) for i in range(4)]
        query, _ = records.queries(papers)
        _, fit, evaluation, _ = mention_split.plan(papers, query, {})
        rows = slots({"alert36-01-shared-1", "alert36-04-ordinary-4"})
        check = f.freeze(f.serialize(fit, evaluation, rows, False), self.file, True)
        self.assertEqual(check, f.freeze(f.serialize(fit, evaluation, rows, True), self.file, False))
        expected = [(c, i, k) for c in ("nlm", "med")
                    for i, k in enumerate(sorted(evaluation[c]))]
        values = list(map(f.json.loads, self.file.read_bytes().splitlines()))
        self.assertEqual([(v["source"], v["index"], v["ticket"]) for v in values], expected)
        self.assertTrue(all("y" not in x and "hidden" not in x and len(x["decisions"]) == 153
                            for x in values))

    def test_file_guard_rejects_last_identifier(self):
        hooks = []
        with patch.object(sys, "addaudithook", side_effect=hooks.append):
            f.guard(self.root/"inputs", self.root/"outputs", self.root/"upstream")
        self.assertEqual(len(hooks), 1)
        inspect = hooks[0]
        inspect("open", (str(self.root/"inputs"/"policy.local"), "r", 0))
        inspect("open", (str(self.file.parent/"outputs"/"predictions.local"), "x", f.os.O_CREAT))
        for name in ("inputs/hidden.local", "other/hidden.local", "outputs/changed.local",
                     "upstream/outcomes.lock", "raw/a001.xml", "raw/mm.gz", "raw/train.lst"):
            with self.assertRaises(PermissionError):
                inspect("open", (str(self.root/name), "r", 0))
        with self.assertRaises(PermissionError):
            inspect("open", (str(self.root/"inputs"/"fit.local"), "w", f.os.O_RDWR))
        with self.assertRaises(PermissionError):
            inspect("socket.connect", ())


if __name__ == "__main__":
    unittest.main()
