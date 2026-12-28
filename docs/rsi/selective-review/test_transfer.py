"""Synthetic transfer checks. No model, real collection or remote service."""

from contextlib import redirect_stdout
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import transfer as t


def _document(i):
    return dict(id=str(i), infons=dict(relevant="YES" if i % 3 == 0 else "no"),
                passages=[dict(infons=dict(type="Title"), text=f"FakeHeading {i} q{i % 7}"),
                          dict(infons=dict(type="Abstract"), text=f"FakeBody {i} t{i % 11}")])


def _archive(train, test):
    stream = BytesIO()
    with ZipFile(stream, "w") as z:
        z.writestr("PMtask_Triage_TrainingSet.json", json.dumps(dict(documents=train)))
        z.writestr("PMtask_Triage_TestSet.json", json.dumps(test))
        z.writestr("unrelated.json", "not JSON")
    return stream.getvalue()


def _hash(data):
    return sha256(data).hexdigest()


def _order(docs):
    return sorted(docs, key=lambda d: _hash(("vf-transfer-2/" + d["id"]).encode("ascii")))


def _panels():
    return ([_document(72000000 + i) for i in range(4082)],
            [_document(73000000 + i) for i in range(1427)])


class Transfer(unittest.TestCase):
    def test_joint_exclusions_and_missing_values(self):
        a = [_document(i) for i in range(1, 9)]
        b = [_document(i) for i in range(11, 17)]
        b[0]["id"] = a[0]["id"]
        b[1]["passages"][0]["text"] = "FAKEHEADING!! 2 q2"
        b[2]["passages"][1]["text"] = "fakeBody/3 + t3"
        a[3]["passages"][0]["text"] = "..."
        b[3]["passages"][1]["text"] = a[3]["passages"][1]["text"]
        del a[4]["id"]
        del a[5]["infons"]["relevant"]
        del b[4]["passages"]
        for row in a[:5] + b[:5]:
            row["infons"]["relevant"] = "invalid and must be ignored"
        clean, removed = t._partition(dict(training=a, test=b))
        self.assertEqual([len(clean[k]) for k in ("training", "test")], [2, 1])
        self.assertEqual(removed["training"], dict(missing=2, duplicate_id=1,
                         duplicate_title=1, duplicate_body=1, missing_label=1))
        self.assertEqual(removed["test"], dict(missing=1, duplicate_id=1,
                         duplicate_title=1, duplicate_body=2, missing_label=0))
        a[-1]["infons"]["relevant"] = "unknown"
        with self.assertRaisesRegex(ValueError, "label"):
            t._partition(dict(training=a, test=b))

    def test_archive_version_and_capacity_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "version"):
            t.build(b"wrong source")
        small = _archive([_document(1)], [_document(2)])
        with patch.object(t, "PIN", _hash(small)), self.assertRaisesRegex(ValueError, "partition"):
            t.build(small)
        train, test = _panels()
        for doc in test[1023:]:
            doc["passages"] = []
        short = _archive(train, test)
        with patch.object(t, "PIN", _hash(short)), patch.object(t, "fit") as fit:
            with self.assertRaisesRegex(ValueError, "complete"):
                t.build(short)
            fit.assert_not_called()

    def test_external_order_training_boundary_and_label_isolation(self):
        train, test = _panels()
        raw = _archive(train, test)
        opened = []
        read_member = ZipFile.read

        def checked(source, name):
            self.assertIn(name, ("PMtask_Triage_TrainingSet.json", "PMtask_Triage_TestSet.json"))
            opened.append(name)
            return read_member(source, name)

        with patch.object(t, "PIN", _hash(raw)), patch.object(ZipFile, "read", checked), \
                patch.object(t, "fit", wraps=t.fit) as fit:
            panel, flow = t.build(raw)
        self.assertEqual(len(set(opened)), 2)
        self.assertEqual(len(opened), 2)
        self.assertEqual(fit.call_count, 1)
        a, b = _order(train), _order(test)
        self.assertEqual(fit.call_args.args[0],
                         [(t.views(*(part["text"] for part in doc["passages"])),
                           int(int(doc["id"]) % 3 == 0)) for doc in a[:1024]])
        self.assertEqual(set(panel), {"support", "target"})
        self.assertEqual(flow["unused"], {"support": 498, "target": 403})
        self.assertEqual(flow["allocated"], dict(fit=1024, support=2560, target=1024))
        self.assertEqual(flow["capacity"], dict(support=38, target=44))
        self.assertEqual(flow["positives"]["fit"], sum(int(d["id"]) % 3 == 0 for d in a[:1024]))
        for key, width, ordered in (("support", 10, a[1024:]), ("target", 4, b)):
            self.assertEqual(len(panel[key]), 32)
            flags = []
            for episode in panel[key]:
                self.assertEqual(len(episode), width)
                for pool in episode:
                    self.assertEqual(len(pool), 8)
                    self.assertTrue(all(len(row) == 7 for row in pool))
                    for col in range(6):
                        self.assertEqual(sorted(row[col] for row in pool), list(range(8)))
                    flags.extend(row[6] for row in pool)
            self.assertEqual(flags, [int(int(doc["id"]) % 3 == 0)
                                     for doc in ordered[:32 * width * 8]])
            self.assertEqual(sum(flags), flow["positives"][key])
        encoded = json.dumps([panel, flow])
        for marker in ("FakeHeading", "FakeBody", "72000000", "73000000"):
            self.assertNotIn(marker, encoded)

        for doc in a[1024:] + b:
            doc["infons"]["relevant"] = "yes" if doc["infons"]["relevant"] == "no" else "no"
        changed = _archive(train, test)
        with patch.object(t, "PIN", _hash(changed)):
            other, again = t.build(changed)
        self.assertEqual(again["grouping"], flow["grouping"])
        for name in panel:
            self.assertEqual(other[name], [[[row[:6] + [1-row[6]] for row in pool]
                                            for pool in episode] for episode in panel[name]])

    def test_local_output_lock_and_failure_record(self):
        raw = _archive(*_panels())

        def fake_get(key, url, pin, record):
            self.assertEqual((key, url, pin), ("bc6", t.PRIOR, _hash(raw)))
            record(dict(source=key, state="begin"))
            record(dict(source=key, state="received", checksum=pin))
            return raw

        with TemporaryDirectory() as folder, patch.object(t, "PIN", _hash(raw)):
            root = Path(folder) / "projection"
            out = StringIO()
            with patch.object(t, "get", fake_get), redirect_stdout(out):
                t.prepare(root)
                with self.assertRaises(FileExistsError):
                    t.prepare(root)
            files = {"panel": "transfer.json", "flow": "flow.json", "events": "transfer.jsonl"}
            self.assertEqual({f.name for f in root.iterdir()}, set(files.values()) | {"transfer.lock"})
            raw_lock = (root / "transfer.lock").read_bytes()
            expected = {key: _hash((root / name).read_bytes()) for key, name in files.items()}
            self.assertEqual(json.loads(raw_lock), dict(archive=_hash(raw), **expected))
            self.assertEqual(out.getvalue(), _hash(raw_lock) + "\n")
            failed = Path(folder) / "failed"
            with patch.object(t, "get", side_effect=RuntimeError("private detail")):
                with self.assertRaisesRegex(RuntimeError, "at fetch"):
                    t.prepare(failed)
            self.assertEqual([f.name for f in failed.iterdir()], ["transfer.jsonl"])
            self.assertEqual(json.loads((failed / "transfer.jsonl").read_bytes()),
                             dict(state="incomplete", step="fetch", kind="RuntimeError"))


if __name__ == "__main__":
    unittest.main()
