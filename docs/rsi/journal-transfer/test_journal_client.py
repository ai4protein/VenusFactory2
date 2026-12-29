"""No live model or historical metadata. Test the exact schema and launch boundary."""

from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess
import unittest
from unittest.mock import patch

import journal_client as client
from journal_client import launch as l, bridge, study
from transport import digest, pack, write


class ConstrainedClient(unittest.TestCase):
    def setUp(self):
        self.holder = TemporaryDirectory()
        self.addCleanup(self.holder.cleanup)
        self.base = Path(self.holder.name).resolve()
        self.meter = study.writers.adapter.runtime()
        self.exe = str(self.base / "simulated executable")
        env = patch.dict(os.environ, {"CODEX_APP_RUNTIME_CLI_PATH": self.exe})
        env.start()
        self.addCleanup(env.stop)
        self.guard = l.Boundary(self.meter, study.FIRST)
        self.guard.temp = self.base.parent

    def test_unneeded_input_rejected(self):
        safe = self.guard
        for name in (
            "teacher.json",
            "successor_packet.json",
            "panels.json",
            "early.json",
            "design_01.jsonl",
            "test.json",
            "actions.json",
            "identity.lock",
        ):
            with self.assertRaises(PermissionError):
                safe.access(l.ROOT / name, False)
        for p in (bridge.packet(study.FIRST), study.PROMPT, study.FIFTH, l.LAUNCH):
            safe.access(p, False)
            with self.assertRaises(PermissionError):
                safe.access(p, True)
        for p in (
            l.BASE / "journal-transfer-input/blinding/test.json",
            l.BASE / "linkage-scale-transfer-receipts/requests.jsonl",
            study.directory(study.NEXT) / "requests.jsonl",
            l.BASE / "linkage-scale-input/metadata/source",
            l.BASE / "heading-link-input/metadata/source",
        ):
            with self.assertRaises(PermissionError):
                safe.access(p, False)
        safe.access(study.directory(study.FIRST) / "attempts.jsonl", True)

    def test_no_other_process_or_connection(self):
        g = self.guard
        cmd = [g.exe, *l.VERSION]
        for args in (
            (g.exe, cmd, str(self.base), {}),
            (g.exe, cmd, str(self.base.parent), g.env),
            ("unknown", cmd, str(self.base), g.env),
            (g.exe, cmd + ["--help"], str(self.base), g.env),
            (g.exe, [g.exe, *l.TURN], str(self.base), g.env),
        ):
            with self.assertRaises(PermissionError):
                g("subprocess.Popen", args)
        for ev in ("os.exec", "os.system", "socket.connect", "socket.getaddrinfo"):
            with self.assertRaises(PermissionError):
                g(ev, ())
        self.assertEqual(g.turns, 0)

    def test_per_thread_version_and_exact_schema(self):
        g = self.guard
        g.can_send = True

        def check(args):
            g.process(g.exe, subprocess.list2cmdline([g.exe, *args]), str(self.base), g.env)

        with self.assertRaises(PermissionError):
            check(l.TURN)
        check(l.VERSION)
        write(
            self.base / "schema.json",
            dict(
                type="object",
                required=list(l.FIELDS),
                additionalProperties=False,
                properties={k: {"type": "string"} for k in l.FIELDS},
            ),
        )
        for i in (1, 2, 3, 5, 6, 12, 13, len(l.TURN) - 1):
            altered = list(l.TURN)
            altered[i] = "modified"
            with self.assertRaises(PermissionError):
                check(altered)
        check(l.TURN)
        self.assertEqual(g.turns, 1)
        with self.assertRaises(PermissionError):
            check(l.TURN)
        g.turns = 96
        check(l.VERSION)
        with self.assertRaises(PermissionError):
            check(l.TURN)

    def test_bad_schema(self):
        g = self.guard
        g.can_send = True
        write(self.base / "schema.json", dict(type="object"))
        g.process(g.exe, [g.exe, *l.VERSION], str(self.base), g.env)
        with self.assertRaises(PermissionError):
            g.process(g.exe, [g.exe, *l.TURN], str(self.base), g.env)

    def test_actual_invocation_format_without_starting_a_process(self):
        """Feed the original delivery code into two inert test doubles."""
        g = self.guard
        g.temp = Path(self.holder.name).parent.resolve()
        g.can_send = True

        class EndOfTest(Exception):
            pass

        def version(args, *, cwd, env, **kwargs):
            g.process(g.exe, args, cwd, env)
            return b"codex-cli unit"

        def execute(args, *, cwd, env, **kwargs):
            g.process(g.exe, args, cwd, env)
            raise EndOfTest()

        with (
            patch.object(subprocess, "check_output", side_effect=version),
            patch.object(subprocess, "Popen", side_effect=execute),
        ):
            with self.assertRaises(EndOfTest):
                self.meter.delivery._execute({}, g.exe, "inert", l.FIELDS, 1200)
        self.assertEqual((g.queries, g.turns), (1, 1))

    def test_missing_or_altered_authorization(self):
        with (
            patch.object(client, "ROOT", self.base),
            patch.object(client, "before_publication"),
            patch.object(l, "LAUNCH", self.base / "launch.json"),
            patch.object(bridge, "ROOT", self.base),
        ):
            phase = study.FIRST
            packet = dict(phase=phase)
            probe = dict(client={})
            write(l.LAUNCH, probe)
            write(bridge.packet(phase), packet)
            authentic = dict(dispatch=client.ticket(phase, probe, packet, []))
            write(self.base / "transfer.lock", authentic)
            key = digest(pack(authentic))
            self.assertEqual(client.authenticate(phase, key, probe)[0], packet)
            for token, record in [("x", probe), ("e" * 64, probe), (key, dict(probe, turns=1))]:
                with self.assertRaises(ValueError):
                    client.authenticate(phase, token, record)

    def test_closed_phases(self):
        with (
            patch.object(client, "ROOT", self.base),
            patch.object(study, "ROOT", self.base),
            patch.object(bridge, "ROOT", self.base),
            patch.object(study, "directory", side_effect=lambda s: self.base / s),
        ):
            client.before_publication(study.FIRST)
            write(self.base / "teacher.json", {})
            with self.assertRaises(ValueError):
                client.before_publication(study.FIRST)
            client.before_publication(study.NEXT)
            write(self.base / "actions.lock", {})
            with self.assertRaises(ValueError):
                client.before_publication(study.NEXT)
