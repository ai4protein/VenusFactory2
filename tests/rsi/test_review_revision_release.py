"""The public audit must fail closed and keep simulated cases outside the study."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
STUDY = Path("docs/rsi/revision-alerts")
CLI = Path("scripts/rsi/evaluation/audit_alerts.py")


def run(*args, folder=ROOT, ok=True):
    env = dict(os.environ, VF2_ALERT_CACHE=str(folder/"not-a-private-cache"))
    out = subprocess.run([sys.executable, "-I", "-B", "-S", "-W", "error", "-X", "utf8", *args],
                         cwd=folder, capture_output=True, text=True, env=env, timeout=60)
    if (out.returncode == 0) != ok:
        raise AssertionError((out.returncode, out.stdout, out.stderr))
    return out


class TestRevisionStop(unittest.TestCase):
    def test_results(self):
        result = json.loads(run(str(CLI), "--json").stdout)
        self.assertEqual(result["first_repeats"], 10)
        self.assertEqual((result["attempts"], result["pages"]), (994, 993))
        self.assertEqual(result["status"], "stopped before fitting")
        self.assertEqual(result["diagnostic"], dict(papers=1093, events=194, unmatched_events=0,
                                                   unmatched_papers=369, preprints_only=70))
        self.assertEqual((result["assigned_development"], result["development_events"]), (345, 0))
        self.assertEqual(len(result["failures"]), 5)
        self.assertEqual(result["reserved"], 956)
        self.assertEqual([result[k] for k in ("requests", "model_tokens", "scored")], [0, 0, 0])
        self.assertIn("956 reserved targets", run(str(CLI)).stdout)

    def test_modified_receipt_or_later_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            folder = root/STUDY
            folder.mkdir(parents=True)
            (root/CLI).parent.mkdir(parents=True)
            shutil.copyfile(ROOT/CLI, root/CLI)
            for src in (ROOT/STUDY).iterdir():
                if src.is_file() and src.suffix in (".json", ".md", ".py"):
                    shutil.copyfile(src, folder/src.name)
            run(str(CLI), folder=root)
            for name in ("design.lock", "packet_g1.lock", "verified_g5.lock", "usage.json", "targets.local"):
                with self.subTest(name=name):
                    path = folder/name
                    self.assertFalse(path.exists())
                    path.write_bytes(b"{}")
                    self.assertIn("ValueError", run(str(CLI), folder=root, ok=False).stderr)
                    path.unlink()
            for name in ("admission.json", "development_trace.json", "stop.json", "first_frame.json"):
                with self.subTest(name=name):
                    path = folder/name
                    data = path.read_bytes()
                    path.write_bytes(data+b" ")
                    self.assertIn("ValueError", run(str(CLI), folder=root, ok=False).stderr)
                    path.write_bytes(data)

    def test_inconsistent_counts_even_without_pins(self):
        run("-c", """
from copy import deepcopy
from pathlib import Path
import json
import runpy
r = runpy.run_path("scripts/rsi/evaluation/audit_alerts.py")
def load(name):
    return json.loads((r["AREA"]/(name+".json")).read_bytes())
admission = load("admission")
roles = load("eligibility")["allocation"]
parts = load("partitions")
stop = load("stop")
trace = load("development_trace")
sources = load("eligibility")["linkage"]["hits"]
r["verify_gate"](admission, roles, parts, stop)
r["verify_trace"](trace, admission, sources)
for subject, path, value in [
    (admission, ["admitted"], True),
    (admission, ["events", 0], [16, 46]),
    (admission, ["events", 1], [True, 30]),
    (admission, ["failures"], []),
    (admission, ["model"], {}),
    (stop, ["model_tokens"], 1),
    (stop, ["reserved", "cell_biology"], 479),
    (trace, ["primary", "by_membership", 0], [850, 1]),
    (trace, ["overlaps", "preprints"], 69),
    (trace, ["direct_sources", "preprints", "v1_doi"], 193),
    (trace, ["periods", "2021-Q1", "no_direct_contact"], 59),
]:
    changed = deepcopy(subject)
    obj = changed
    for name in path[:-1]:
        obj = obj[name]
    obj[path[-1]] = value
    try:
        if subject is trace:
            r["verify_trace"](changed, admission, sources)
        else:
            r["verify_gate"](changed if subject is admission else admission, roles, parts,
                             changed if subject is stop else stop)
    except ValueError:
        continue
    raise AssertionError(path)
""")

    def test_examples_do_not_copy_study_data(self):
        run("-c", """
from pathlib import Path
import runpy
import tempfile
r = runpy.run_path("docs/rsi/revision-alerts/check_examples.py")
with tempfile.TemporaryDirectory() as d:
    path = r["stage"](Path(d).resolve())
    assert (path/"simulation_followup.json").is_file()
    for name in ("collection.json", "eligibility.json", "partitions.json", "admission.json",
                 "development_trace.json", "design.lock", "stop.json"):
        assert not (path/name).exists()
""")


if __name__ == "__main__":
    unittest.main()
