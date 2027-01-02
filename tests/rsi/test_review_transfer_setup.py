"""Exercise dated replication in a clean interpreter with only public inputs."""
from pathlib import Path
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[2]
STUDY = ROOT/"docs/rsi/revision-transfer"


def isolated(code, target):
    allowed = {"PATH", "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "PATHEXT", "PROGRAMDATA",
               "LOCALAPPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "LANG", "LC_ALL"}
    env = {k: v for k, v in os.environ.items() if k.upper() in allowed}
    env.update(HOME=str(target.parent), TMPDIR=str(target.parent), TMP=str(target.parent), TEMP=str(target.parent))
    program = """
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import check_examples as examples
import prepare
target = Path(sys.argv[2])
def rejected(text, function, *args):
    try:
        function(*args)
    except ValueError as error:
        assert text in str(error), str(error)
    else:
        raise AssertionError('Unexpected acceptance')
"""
    subprocess.run([sys.executable, "-I", "-B", "-S", "-W", "error", "-X", "utf8",
                    "-c", program+code, str(STUDY), str(target)], cwd=target, env=env, check=True,
                   stdin=subprocess.DEVNULL, timeout=120)


class TestTransferSetup(unittest.TestCase):
    def check(self, program):
        with TemporaryDirectory(prefix="test-transfer-") as tmp:
            path = Path(tmp).resolve()/"methods"
            path.mkdir()
            isolated(program, path)

    def test_reproduce_sources_and_isolate_receipts(self):
        self.check("""
folder = examples.stage(target)
assert folder == target/prepare.STUDY
library = prepare.stage(target, True)
assert len(library) == 330 and not list(target.rglob("*.local"))
assert not any((folder/n).exists() for n in (
    "collection.json", "admission.json", "eligibility.json",
    "partitions.json", "design.lock", "prediction.lock", "charges_g1.json"))
assert not list(folder.rglob("*.csv"))
for name in ("HYPOTHESES.md", "alert_inputs.py", "alert_evaluate.py", "alert_aggregate.py"):
    text = (folder/name).read_text(encoding="utf8")
    assert "2024" in text
assert "2026" in (folder/"HYPOTHESES.md").read_text(encoding="utf8")
record = json.loads((folder/"simulation_followup.json").read_bytes())
assert record["generated"] == record["verified"] == 153
assert record["requests"] == 0 and record["synthetic"] is True
assert [r["assignments"] for r in record["waves"]] == [9, 36, 36, 36, 36]
assert all(r["status"]["invalid_expression"] == 1 for r in record["waves"])
assert set(record["sources"]["files"].items()) <= set(library.items())
""")

    def test_refuse_changed_or_unexpected_python(self):
        self.check("""
folder = examples.stage(target)
rejected("empty", prepare.stage, target)
file = folder/"alert_inputs.py"
data = file.read_bytes()
file.write_bytes(data+b"# deliberate change\\n")
rejected("Changed file", prepare.stage, target, True)
file.write_bytes(data)
(folder/"statistics.py").write_text("raise ImportError\\n", encoding="ascii")
rejected("Unexpected module", prepare.stage, target, True)
""")

    def test_require_expected_calendar_and_clean_destination(self):
        self.check("""
rejected("separate", prepare.stage, prepare.HERE, True)
rejected("absolute", prepare.stage, Path("relative"), True)
rejected("calendar", prepare.calendar_copy, "HYPOTHESES.md", b"another study")
rejected("Different source", prepare.checked, prepare.HERE/"prepare.py", "0"*64)
sentinel = target/"saved"
sentinel.write_bytes(b"keep")
rejected("empty", prepare.stage, target)
assert sentinel.read_bytes() == b"keep" and len(list(target.iterdir())) == 1
""")

    def test_workflow_needs_disposable_inputs_and_no_client(self):
        self.check("""
from unittest.mock import patch
import os
import check_pipeline as pipe

area = target/prepare.STUDY
cache = target.parent/"fictional"
area.mkdir(parents=True)
cache.mkdir()
with patch.dict(os.environ, {}, clear=True):
    rejected("Wrong cache", pipe.check_workspace, area, target)
    marker = target.parent/pipe.INDICATOR
    marker.write_text("unmarked", encoding="ascii")
    rejected("marker", pipe.check_workspace, area, cache)
    marker.write_text(pipe.MARK, encoding="ascii")
    pipe.check_workspace(area, cache)
    for name in ("CODEX_APP_RUNTIME_CLI_PATH", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        with patch.dict(os.environ, {name: "placeholder"}):
            rejected("client", pipe.check_workspace, area, cache)
""")

    def test_check_replay_bytes_and_counts(self):
        self.check("""
receipt = json.loads(prepare.checked(prepare.HERE/"rehearsal_followup.json", examples.REPLAY))
assert receipt["synthetic"] is True and receipt["requests"] == 0
assert set(receipt["counts"]) == {"bioinformatics", "cancer_biology"}
assert receipt["targets"] == 600 and receipt["histories"] == 153*600
assert receipt["decisions"] == 153*600*36
line = "synthetic {digest} {bytes} {counts}".format(**receipt)
examples.verify_replay(line, receipt)
from collections import Counter
nested = {k: Counter(v) for k, v in receipt["counts"].items()}
structured = "synthetic {digest} {bytes} {counts}".format(**dict(receipt, counts=nested))
examples.verify_replay(structured, receipt)
rejected("format", examples.verify_replay, structured.replace("Counter(", "Unknown("), receipt)
rejected("Invalid replay", examples.verify_replay, line, dict(receipt, counts={}))
rejected("differ", examples.verify_replay, line, dict(receipt, digest="1"*64))
rejected("differ", examples.verify_replay, line, dict(receipt, bytes=0))
rejected("mode", examples.verify_replay, line, dict(receipt, independent=False))
rejected("Inconsistent", examples.verify_replay, line, dict(receipt, forecasts=0))
""")


if __name__ == "__main__":
    unittest.main()
