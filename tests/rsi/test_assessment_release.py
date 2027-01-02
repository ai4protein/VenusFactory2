"""Check the released reader and the isolation of its simulated writing tests."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
STUDY = ROOT / "docs" / "rsi" / "assessment-changes"
READER = ROOT / "scripts" / "rsi" / "evaluation" / "audit_assessment.py"


def runner():
    spec = importlib.util.spec_from_file_location("assessment_examples", STUDY / "check_examples.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class AssessmentRelease(TestCase):
    def test_public_reader_without_site_packages_or_private_directories(self):
        with TemporaryDirectory() as temp:
            env = os.environ.copy()
            for name in ("VF2_REVIEW_XML", "VF2_REVIEW_CACHE", "CODEX_APP_RUNTIME_CLI_PATH"):
                env.pop(name, None)
            result = subprocess.run([sys.executable, "-I", "-S", "-B", "-W", "error", str(READER)],
                                    capture_output=True, text=True, cwd=temp, env=env,
                                    timeout=120, check=True)
            self.assertEqual(list(Path(temp).iterdir()), [])
        self.assertIn("Later manuscripts, changed, stable 230 94 136", result.stdout)
        self.assertIn("Writing requests, valid, invalid, measured tokens 180 180 0 6075288", result.stdout)
        self.assertIn("learning 0/20 criteria unmet", result.stdout)
        self.assertIn("decisions 3/10 criteria unmet", result.stdout)
        self.assertIn("procedure 4/16 criteria unmet", result.stdout)

    def test_simulation_starts_before_reservation(self):
        examples = runner()
        source = STUDY / "test_consumption.py"
        receipt = STUDY / "packet_g1.lock"
        original = receipt.read_bytes()
        with TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            fresh = examples.stage(root)
            self.assertEqual((fresh / source.name).read_bytes(), source.read_bytes())
            self.assertFalse(any(fresh.glob("*_g[1-5].*")))
            self.assertFalse(any(fresh.glob("*.csv")))
            self.assertFalse((fresh / "prediction.lock").exists())
            self.assertFalse((fresh / "outcomes.lock").exists())
            self.assertRaises(FileExistsError, examples.stage, root)
        self.assertEqual(receipt.read_bytes(), original)

    def test_reject_unexpected_paths_and_incomplete_test_list(self):
        examples = runner()
        original = json.loads((STUDY / "example_inputs.json").read_bytes())
        for folder, name in (("../docs", "trial.py"), ("docs/rsi/earlier", "../trial.py"),
                             ("docs/rsi/earlier", "raw.local"), ("src/agent/scientist", "a/b.py")):
            with patch.object(examples.json, "loads", return_value={folder: [name]}):
                self.assertRaises(ValueError, examples.sources)
        files = original["docs/rsi/assessment-changes"]
        files.remove("test_consumption.py")
        with patch.object(examples.json, "loads", return_value=original):
            with self.assertRaisesRegex(ValueError, "all simulated tests"):
                examples.sources()
