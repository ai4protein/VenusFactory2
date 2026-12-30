from hashlib import sha256
import json
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import verify_release as v


class PublicRelease(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.marker = self.root/"SYNTHETIC.txt"
        self.marker.write_bytes(v.MARKER)
        for file, _, *keys in v.COMMANDS:
            for key in [file, *keys]:
                (self.root/key).write_text(key, encoding="utf8")
        self.key = self.fingerprint("mechanisms.lock")
        info = dict(primary=self.fingerprint("effects.lock"),
                    replay=self.fingerprint("hybrids_verified.lock"), blocks=12)
        (self.root/"mechanisms.lock").write_bytes(json.dumps(info).encode())
        self.args = ["--fixture", self.fingerprint("mechanisms.lock")]

    def fingerprint(self, filename):
        return sha256((self.root/filename).read_bytes()).hexdigest()

    def test_marker_and_pin(self):
        pins = v.inputs(self.args, self.root)
        self.assertEqual(pins["mechanisms.lock"], self.args[1])
        for args in ([], ["--study", self.args[1]], ["--fixture", self.key],
                     ["--fixture", "abc"], ["--compute", self.args[1]]):
            with self.assertRaises(ValueError):
                v.inputs(args, self.root)
        self.marker.write_bytes(b"")
        with self.assertRaises(ValueError):
            v.inputs(self.args, self.root)

    def test_reject_exchanged_manifests(self):
        for key in ("effects.lock", "hybrids_verified.lock"):
            p = self.root/key
            p.write_bytes(b"exchanged")
            with self.assertRaises(ValueError):
                v.inputs(self.args, self.root)
            p.write_bytes(key.encode())

    def test_public_order_and_no_dispatch(self):
        from unittest.mock import Mock
        endpoint = Mock()
        with patch.object(v, "ROOT", self.root), patch.object(v.subprocess, "run", endpoint):
            with redirect_stdout(StringIO()):
                v.run(self.args)
        commands = [c.args[0] for c in endpoint.call_args_list]
        self.assertEqual([cmd[7] for cmd in commands], [
            "--public", "--batched", "--scalar", "--check", "--replay", "--check"])
        for call in endpoint.call_args_list:
            cmd = call.args[0]
            self.assertNotIn("write_run.py", cmd)
            self.assertTrue(call.kwargs["check"])
            self.assertNotIn("HOME", call.kwargs["env"])
            self.assertEqual(call.kwargs["stdin"], v.subprocess.DEVNULL)

    def test_stop_on_first_subprocess_failure(self):
        with patch.object(v, "ROOT", self.root), patch.object(
                v.subprocess, "run", side_effect=RuntimeError("failed")) as endpoint:
            with self.assertRaises(RuntimeError), redirect_stdout(StringIO()):
                v.run(self.args)
        self.assertEqual(endpoint.call_count, 1)
