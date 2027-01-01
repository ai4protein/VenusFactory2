import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from availability import pack, sha
import access_archive as records
from test_access_choices import simulated
from test_forecasts import data as generated


def fixture():
    ref = records.first.w.trials.f.fit(generated(92, 16))
    sample = {}
    for k, role in enumerate(records.TASKS):
        values = generated(55+k, 2)
        sample[role] = [dict(x=[[*x.values, x.band] for x in features], known=list(y[:4]),
                             previous=False, own=False) for features, y in values]
    data = dict(tasks=sample, references={k: ref.describe() for k in sample})
    return ref, json.loads(pack(data)), simulated()


class Archive(TestCase):
    def test_round_trip(self):
        ref, data, rows = fixture()
        for role in records.TASKS:
            rules = records.first.library(rows)[:3]
            peer = records.second.programs(rows)[:3]
            with TemporaryDirectory() as p:
                root = Path(p).resolve()
                x = data["tasks"][role][1]
                entry = records.record(root, role, 1, x, {role: ref}, rules, write=True)
                self.assertEqual(entry["rows"], 15)
                same = records.record(root, role, 1, x, {role: ref}, rules, write=False)
                self.assertEqual(entry, same)
                self.assertEqual(records.verify(root, role, 1, x, data["references"], peer, entry),
                                 entry["numerical"])
                with self.assertRaises(FileExistsError):
                    records.record(root, role, 1, x, {role: ref}, rules, write=True)
                with self.assertRaises(ValueError):
                    records.verify(root, role, 1, x, data["references"], peer[::-1], entry)

    def test_edited_block(self):
        ref, data, rows = fixture()
        role = records.TASKS[0]
        rules = records.first.library(rows)[:1]
        with TemporaryDirectory() as path:
            root = Path(path).resolve()
            row = data["tasks"][role][0]
            info = records.record(root, role, 0, row, {role: ref}, rules, write=True)
            target = root/records.filename(role, 0)
            for field, value in (("bytes", info["bytes"]-1), ("numerical", "2"*64), ("compressed", "8"*64)):
                with self.assertRaises(ValueError):
                    records.inspect(target, dict(info, **{field: value}))
            extra = target.read_bytes()+b"extra"
            target.write_bytes(extra)
            with self.assertRaises(ValueError):
                records.inspect(target, dict(info, compressed=sha(extra)))
            with self.assertRaises(ValueError):
                records.closed(root, data["tasks"])

    def test_completed_manifest(self):
        refs = {k: [0, 0] for k in records.TASKS}
        summaries = {k: [dict(rows=180, index=i, numerical=sha(pack([k, i]))) for i in range(2)] for k in refs}
        total = records.counts(refs, summaries)
        self.assertEqual({k: v["records"] for k, v in total.items()}, {k: 360 for k in refs})
        summaries["text"].reverse()
        with self.assertRaises(ValueError):
            records.counts(refs, summaries)
