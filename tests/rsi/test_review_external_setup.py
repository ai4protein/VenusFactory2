"""Test the new reader, method assembly and synthetic runner in a fresh interpreter."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


HERE = Path(__file__).resolve().parents[2]/"docs/rsi/revision-external"


class SetupTests(unittest.TestCase):
    def isolated(self, body):
        preamble = (
            "import json, sys, unittest\n"
            "from pathlib import Path\n"
            "sys.path.insert(0, sys.argv[1])\n"
            "import checks, prepare\n"
            "test = unittest.TestCase()\n"
            "work = Path(sys.argv[2])\n"
        )
        with TemporaryDirectory() as tmp:
            subprocess.run(
                [sys.executable, "-B", "-I", "-S", "-W", "error", "-c",
                 preamble + body, str(HERE), str(Path(tmp).resolve())],
                check=True, cwd=tmp, stdin=subprocess.DEVNULL,
            )

    def test_complete_methods(self):
        self.isolated("""
files = prepare.inputs()
index = prepare.manifest(files)
test.assertEqual(len(index), 333)
test.assertEqual(prepare.fingerprint(index), checks.METHODS)
test.assertFalse(any(k.startswith("docs/rsi/revision-transfer/") for k in index))
area = prepare.STUDY
history = json.loads(files[area/"history.json"])
test.assertEqual(len(set(history["all_sources"])), 25)
test.assertEqual(history["excluded"][-1]["record"], prepare.STOPPED)
test.assertIn(b"len(inventories) == 25", files[area/"alias_bridge.py"])
test.assertIn(b'"chronology"', files[area/"screen.py"])
test.assertIn(b"VF2_REVIEW_CACHE", files[area/"alert_protocol.py"])
entry = files[area/"issue.py"]
test.assertEqual(entry.count(b"preflight.check("), 1)
test.assertLess(entry.index(b"preflight.check("), entry.index(b"client.binary("))
""")

    def test_unchanged_scoring(self):
        self.isolated("""
old, new = prepare.previous(), prepare.inputs()
source, target = prepare.PRIOR.relative_to(prepare.ROOT), prepare.STUDY
for name in ("alert_evaluate.py", "possible.py", "alert_summary.py",
             "observations/prefix_forecasts.py", "observations/prefix_totals.py",
             "observations/budget_curves.py"):
    test.assertEqual(old[source/name], new[target/name], name)
test.assertRaises(ValueError, prepare.stage, prepare.ROOT, True)
test.assertRaises(ValueError, prepare.stage, prepare.HERE, True)
""")

    def test_export_tampering(self):
        self.isolated("""
checks.export(work)
checks.export(work, True)
test.assertRaises(ValueError, checks.export, work)
test.assertRaises(ValueError, checks.export, prepare.HERE, True)
test.assertRaises(ValueError, checks.once, "abcabc", "abc", "x")
test.assertRaises(ValueError, checks.once, "abc", "def", "x")
extra = work/"unverified.py"
extra.write_bytes(b"")
test.assertRaises(ValueError, checks.export, work, True)
extra.unlink()
(work/"pace.py").write_bytes(b"# incomplete")
test.assertRaises(ValueError, checks.export, work, True)
""")

    def test_child_starts_without_builder_modules(self):
        self.isolated("""
import subprocess
checks.export(work)
code = (
    "import sys; sys.path.insert(0, sys.argv[1]); import check_pipeline as trial; "
    "assert trial.STUDY.as_posix() == sys.argv[2]; "
    "assert not {'intake', 'prepare', 'check_examples'}.intersection(sys.modules)"
)
subprocess.run(
    [sys.executable, "-B", "-I", "-S", "-W", "error", "-c", code,
     str(work), prepare.STUDY.as_posix()],
    check=True, cwd=work, stdin=subprocess.DEVNULL,
)
""")

    def test_replay_is_synthetic(self):
        self.isolated("""
record = json.loads(prepare.read(prepare.HERE/"rehearsal_followup.json", checks.REPLAY))
test.assertIs(record["synthetic"], True)
test.assertIs(record["independent"], True)
test.assertEqual(record["requests"], 0)
test.assertEqual(set(record["counts"]), {"plant_biology", "immunology"})
for field in record["counts"].values():
    test.assertEqual(field["targets"], 300)
    test.assertEqual(field["histories"], 153 * field["targets"])
    test.assertEqual(field["decisions"], 36 * field["histories"])
for key in ("targets", "histories", "patterns", "forecasts", "decisions"):
    test.assertEqual(sum(field[key] for field in record["counts"].values()), record[key])
""")
