"""Offline replay must fail closed even when a receipt or schedule is resealed."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import CompletedProcess
import tempfile
import unittest
from unittest.mock import patch

from scripts.evidence_lab import replay_memory as replay


class ReplayStudy(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.folder = Path(d.name).resolve()
        (self.folder/"calls").mkdir()
        self.file = self.folder/"calls"/"g1-c1-shared.json"
        self.file.write_bytes(b"{}\r\n")
        self.schedule(["g1-c1-shared"])

    def schedule(self, names):
        dispatch = json.dumps(dict(slots=names)).encode()
        (self.folder/"dispatch.json").write_bytes(dispatch)
        seal = dict(receipts={n: sha256(b"{}\n").hexdigest() for n in names},
                    dispatch=sha256(dispatch).hexdigest())
        (self.folder/"locked.json").write_bytes(json.dumps(seal).encode())

    def test_digest_and_order(self):
        self.assertEqual(len(replay.ledger(self.folder, 1)["receipts"]), 1)
        self.file.write_bytes(b'{"different":true}')
        with self.assertRaisesRegex(ValueError, "Changed receipt"):
            replay.ledger(self.folder, 1)
        self.schedule(["g1-c1-shared"]*2)
        with self.assertRaisesRegex(ValueError, "Schedule"):
            replay.ledger(self.folder, 2)

    def test_extra_missing_and_unsafe(self):
        self.file.rename(self.file.with_suffix(".pending"))
        with self.assertRaisesRegex(ValueError, "unfinished"):
            replay.ledger(self.folder, 1)
        self.schedule(["../outside"])
        with self.assertRaisesRegex(ValueError, "Schedule"):
            replay.ledger(self.folder, 1)

    def test_subprocess_is_offline(self):
        with patch.object(replay.subprocess, "run", return_value=CompletedProcess([], 0)) as run:
            with self.assertRaises(ValueError):
                replay.verify("run_memory")
            run.assert_not_called()
            for name in replay.CHECKS:
                self.assertEqual(replay.verify(name), name)
                args = run.call_args.args[0]
                self.assertEqual(args[-2:], ["-m", "scripts.evidence_lab."+name])
                self.assertTrue({"-E", "-S", "-B"} <= set(args))
                self.assertFalse({"--write", "--collect", "--open"} & set(args))

    def test_archive_changes_during_replay(self):
        with patch.object(replay, "preflight", side_effect=[1, 2]), \
                patch.object(replay, "verify", side_effect=lambda x: x), patch("builtins.print"):
            with self.assertRaisesRegex(ValueError, "during verification"):
                replay.replay(2)

    def test_cross_check_topic_order_eligibility_and_coverage(self):
        meta = dict(topics=2, candidates=360, retained_topics=[110, 111],
                    pool_sizes={"110": [20]*9, "111": [20]*9})

        def write(ids):
            (self.folder/"inventory.json").write_text(json.dumps(meta))
            panel = dict(meta=meta, rows=[dict(topic=t) for t in ids])
            (self.folder/"panel.json").write_text(json.dumps(panel))

        write([110, 111])
        replay.topic_inventory(self.folder)
        for ids in ([110], [111, 110], [110, 110], [110, 135]):
            write(ids)
            with self.assertRaisesRegex(ValueError, "eligibility"):
                replay.topic_inventory(self.folder)
        meta["candidates"] = 359
        write([110, 111])
        with self.assertRaisesRegex(ValueError, "coverage"):
            replay.topic_inventory(self.folder)
