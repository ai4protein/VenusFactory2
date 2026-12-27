"""Build a compact offline replay of historical controls and simulations from Git."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED


ROOT = Path(__file__).resolve().parents[3]
FILES = {
    "docs/rsi/reset-study": (
        "IDENTIFICATION.md PRECISION.md PLANNING_RESULTS.md POWER_PLAN.md POWER_RESULTS.md "
        "RULES.md precision.py precision.json precision_exact.json check_precision.py "
        "power_scenarios.py power.json power_verified.json test_precision.py test_power.py "
        "test_updater_replay.py ORDER_PLAN.md ORDER_RESULTS.md order_study.py order.json "
        "check_order.py test_order_check.py test_order_study.py CONTEXT.md CLAIM_REVIEW.md"
    ),
    "docs/rsi/venue-editor": (
        "evolution.py scalar_editor.py development.json ledger.json registration.json sealed.json"
    ),
    "docs/rsi/opportunity-pilot": "opportunities.py check_exposure.py PLAN.md",
    "docs/rsi/salience-study": "support.py",
    "src/agent/scientist": "__init__.py",
    "src/agent/scientist/evidence_lab": (
        "__init__.py salience.py screening.py matched_votes.py revision_rule.py"
    ),
    "tests/rsi": "test_revision_rule.py test_matched_votes.py",
}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


INSTRUCTIONS = """# One-step learning controls and simulation

Run `python -B replay.py` after extraction with Python 3.12 or 3.14 and NumPy 2.5.5.
No provider, private metadata, bundled environment or network connection is needed.
For scalar estimates alone, run `python -B -S docs/rsi/reset-study/check_precision.py`.
Study notes are in `docs/rsi/reset-study`. Start with PLANNING_RESULTS.md, POWER_RESULTS.md and ORDER_RESULTS.md.
Some links in those files refer to the full repository at the commit in the manifest.
The initial outputs precision.json and power.json are audit records. Use
precision_exact.json and power_verified.json for current numerical results.

This is a subset of an offline research repository. The included development
aggregates are from the older seven-year experiment. No original assessment files
or new census records are in this package. It checks historical methods and
simulated precision only. It contains no new agent run or biological result.
"""

RUNNER = '''"""Verify every input before importing the test modules."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

root = Path(__file__).resolve().parent
manifest = json.loads((root/"manifest.json").read_bytes())
for name, digest in manifest["files"].items():
    file = (root/name).resolve(strict=True)
    if not file.is_relative_to(root) or sha256(file.read_bytes()).hexdigest() != digest:
        raise ValueError("Unexpected file "+name)
sys.path[:0] = [str(root/"src"), str(root/"docs/rsi/reset-study"), str(root/"tests/rsi")]
names = ["test_matched_votes", "test_revision_rule", "test_precision", "test_power",
         "test_updater_replay", "test_order_check", "test_order_study"]
result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromNames(names))
if not result.wasSuccessful():
    raise SystemExit(1)
print("Verified", len(manifest["files"]), "files from", manifest["revision"])
'''


def build(target):
    commit = git("rev-parse","HEAD").decode().strip()
    items = {}
    for prefix, children in FILES.items():
        for name in children.split():
            key = prefix+"/"+name
            raw = git("show",commit+":"+key)
            if raw != (ROOT/key).read_bytes().replace(b"\r\n",b"\n"):
                raise ValueError("Checkout differs from committed input "+key)
            items[key] = raw
    items["README.md"] = INSTRUCTIONS.encode()
    items["replay.py"] = RUNNER.encode()
    report = dict(revision=commit,files={k:sha256(v).hexdigest() for k,v in items.items()})
    items["manifest.json"] = (json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
    with ZipFile(target,"x") as z:
        for name in sorted(items):
            info = ZipInfo(name)
            z.writestr(info,items[name],compress_type=ZIP_DEFLATED)
    print(commit, len(items), sha256(Path(target).read_bytes()).hexdigest())


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("archive",type=Path)
    build(cli.parse_args().archive)
