"""Prepare a standalone offline verification directory from committed inputs."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import tarfile
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo

ROOT = Path(__file__).resolve().parents[3]
PREFIX = "docs/rsi/action-credit/"
FILES = {
    "docs/rsi/venue-editor": "evolution.py development.json ledger.json registration.json sealed.json",
    "docs/rsi/opportunity-pilot": "opportunities.py",
    "docs/rsi/reset-study": "precision.py",
    "docs/rsi/salience-study": "support.py",
    "scripts/evidence_lab": "run_feedback.py operator_titles.py",
    "src/agent/scientist": "__init__.py",
    "src/agent/scientist/literature_fallback": "__init__.py accounting.py desktop.py",
    "src/agent/scientist/evidence_lab": (
        "__init__.py action_credit.py revision_rule.py matched_votes.py screening.py salience.py "
        "notebook.py prompts.py credit.py adaptive.py engine.py feedback.py"
    ),
    "tests/rsi": "test_action_credit.py",
}
MODULES = ("audit_cost bank check_install check_returns check_scope diagnosis evaluation index_frame "
           "instrument pilot scalar_vote scope_report scope_sample sensitivity stability "
           "crossover check_crossover failed_slots")
TESTS = ("audit_cost pilot diagnosis install returns check_scope scope sensitivity scalar_vote "
         "stability crossover check_crossover failed_slots")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def checkout(head, files):
    """Only regular, byte-matched files listed in the manifest."""
    data = {}
    # Drain the complete archive, including tar padding, before decoding.
    # Closing a live Git stream at the end marker can fail on Windows.
    raw_archive = git("-c", "core.autocrlf=false", "archive", "--format=tar", head, *sorted(files))
    with tarfile.open(fileobj=io.BytesIO(raw_archive), mode="r:") as archive:
        for f in archive:
            if f.isdir():
                continue
            if not f.isfile() or f.name not in files or f.name in data:
                raise ValueError("Unexpected entry")
            raw = archive.extractfile(f).read()
            if raw != (ROOT/f.name).read_bytes().replace(b"\r\n", b"\n"):
                raise ValueError("Changed checkout "+f.name)
            data[f.name] = raw
    if set(data) != files:
        raise ValueError("Incomplete archive")
    return data


RUN = '''"""Verify a local copy without CLI requests or private article files."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
import unittest
import os

root = Path(__file__).resolve().parent
manifest = json.loads((root/"manifest.json").read_bytes())
for name, digest in manifest["files"].items():
    path = (root/name).resolve(strict=True)
    if not path.is_relative_to(root) or sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Invalid input "+name)
base = root/"docs/rsi/action-credit"
sys.path[:0] = [str(root), str(root/"src"), str(base), str(root/"tests/rsi")]
os.environ.pop("CODEX_APP_RUNTIME_CLI_PATH", None)
def guard(event, args):
    if event in ("socket.connect","socket.getaddrinfo","subprocess.Popen","os.system"):
        raise RuntimeError("Offline replay only")
sys.addaudithook(guard)
tests = unittest.defaultTestLoader.loadTestsFromNames(manifest["tests"])
results = unittest.TextTestRunner(verbosity=1).run(tests)
if not results.wasSuccessful():
    raise SystemExit(1)
if manifest["closed"]:
    for module in ("check_install","evaluation","check_returns","diagnosis","scalar_vote","stability",
                   "crossover","check_crossover","failed_slots"):
        print("Checking", module, flush=True)
        runpy.run_path(str(base/(module+".py")),run_name="__main__")
print("Replayed", manifest["revision"], "closed study", manifest["closed"])
'''


def build(path, *, fixtures=False):
    revision = git("rev-parse","HEAD").decode().strip()
    tests = ["test_"+x for x in TESTS.split()]
    local = [m+".py" for m in MODULES.split()+tests]
    local += ["PROTOCOL.md","DESIGN.md","DIAGNOSIS.md","CROSSOVER.md","instruction.txt","registration.json",
              "sensitivity.json","SENSITIVITY.md","HISTORICAL.md","FAILURES.md"]
    if not fixtures:
        local += ["sealed.json","ledger.json","results.json","diagnosis.json","stability.json",
                  "crossover.json","failure_bounds.json"]
        receipts = sorted(k for k in json.loads((ROOT/PREFIX/"sealed.json").read_bytes())
                          if k.startswith("calls/"))
        if len(receipts) != 60 or any(k.split("/") != ["calls", Path(k).name] or
                                     not k.endswith(".json") for k in receipts):
            raise ValueError("Unexpected receipt inventory")
        local += receipts
    files = {d+"/"+name for d, items in FILES.items() for name in items.split()}
    files.update(PREFIX+name for name in local)
    data = checkout(revision, files)
    instructions = (
        "# Trial decisions on historical literature\n\n"
        "Extract and run `python -B replay.py` with Python 3.12 or 3.14 and NumPy 2.5.5. "
        "The replay needs no credentials, network, model calls or original article files. "
        "See docs/rsi/action-credit for the protocol. The test fixtures exercise error handling. "
        "The archived numerical source is previously used development data. "
        "No manuscript, private census, independent assessment data or active deployment is included. "
        "Some links in the study notes refer to the full repository.\n"
    )
    instructions += ("This build contains fixtures only.\n" if fixtures else
                     "This build includes the recorded model responses and recomputes the evaluation.\n")
    data["README.md"] = instructions.encode()
    data["replay.py"] = RUN.encode()
    manifest = dict(revision=revision, tests=tests+["test_action_credit"], closed=not fixtures,
                    files={k:sha256(v).hexdigest() for k,v in data.items()})
    data["manifest.json"] = (json.dumps(manifest, sort_keys=True, indent=2)+"\n").encode()
    with ZipFile(path,"x") as output:
        for name, raw in sorted(data.items()):
            output.writestr(ZipInfo(name),raw,compress_type=ZIP_DEFLATED)
    print(revision,len(data),sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path",type=Path)
    cli.add_argument("--fixtures",action="store_true")
    args = cli.parse_args()
    build(args.path,fixtures=args.fixtures)
