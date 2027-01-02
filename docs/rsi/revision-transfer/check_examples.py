"""Run the transfer study on synthetic records only, without client credentials."""
import argparse
import ast
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import prepare
from prepare import HERE, STUDY, need


METHODS = "0db30f8d3339f2cb66aa4ca948d4ca30befcb52b615b7b9806fee4b4803fe7ab"
SIMULATION = "f698ae41f475eeae84632f736ce7ea8c5771922fa8d66e018d94c83c55f91b19"
REPLAY = "c9addb47fe28fc6a1c2f2826d0dfc2374b2617e1d3210631da564e62ccafb10b"


def stage(destination):
    manifest = prepare.stage(destination)
    raw = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("ascii")
    need(sha256(raw).hexdigest() == METHODS, "Unexpected method sources")
    need(prepare.stage(destination, True) == manifest, "Input mismatch")
    folder = destination/STUDY
    for name, sig in (("simulation_followup.json", SIMULATION), ("rehearsal_followup.json", REPLAY)):
        data = prepare.checked(HERE/name, sig)
        record = json.loads(data)
        need(record["synthetic"] is True and record["requests"] == 0, "Only invented records are allowed")
        with (folder/name).open("xb") as out:
            need(out.write(data) == len(data), "Short rehearsal record")
    return folder


def verify_replay(text, expected):
    kind, digest, size, suffix = text.strip().split(" ", 3)
    need(kind == "synthetic" and expected["independent"] is True, "Unexpected replay mode")
    need(digest == expected["digest"] and int(size) == expected["bytes"], "Invented forecasts differ")
    # Each interpreter reports per-field counts with collections.Counter.
    # Parse integer dictionaries only. Never evaluate a call from the child.
    tree = ast.parse(suffix, mode="eval").body
    need(isinstance(tree, ast.Dict) and len(tree.keys) == 2, "Unexpected replay fields")
    fields = {}
    for key, item in zip(tree.keys, tree.values, strict=True):
        if isinstance(item, ast.Call):
            need(isinstance(item.func, ast.Name) and item.func.id == "Counter"
                 and len(item.args) == 1 and not item.keywords, "Unexpected count format")
            item = item.args[0]
        need(isinstance(item, ast.Dict), "Unexpected counts")
        counts = ast.literal_eval(item)
        need(len(item.keys) == len(counts) and all(type(n) is int for n in counts.values()), "Invalid integers")
        fields[ast.literal_eval(key)] = counts
    need(fields == expected["counts"], "Invalid replay counts")
    need(set(fields) == {"bioinformatics", "cancer_biology"}, "Unexpected study fields")
    for name in ("patterns", "forecasts", "histories", "targets", "decisions"):
        need(sum(r[name] for r in fields.values()) == expected[name], "Inconsistent totals")


def test_environment(root):
    try:
        import numpy
    except ImportError as error:
        raise SystemExit("Install NumPy in the test interpreter before running this check.") from error
    # The import-order test starts the child interpreter without site packages.
    # Pass the installed NumPy directory explicitly, including inside a venv.
    keep = {"PATH", "WINDIR", "SYSTEMROOT", "SYSTEMDRIVE", "COMSPEC", "PATHEXT", "PROGRAMFILES",
            "PROGRAMFILES(X86)", "PROGRAMDATA", "LOCALAPPDATA", "LANG", "LC_ALL"}
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    deps = str(Path(numpy.__file__).resolve().parents[1])
    env.update(PYTHONPATH=os.pathsep.join((str(root/"src"), deps)),
               HOME=str(root.parent), TMPDIR=str(root.parent), TMP=str(root.parent), TEMP=str(root.parent),
               PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", PYTHON_DOTENV_DISABLED="1",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    return env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=int, metavar="WORKERS", choices=range(1, 7),
                        help="Also run both prediction interpreters on 600 synthetic papers with 1 to 6 workers.")
    args = parser.parse_args()
    need(__debug__, "Keep assertions enabled")
    with TemporaryDirectory(prefix="vf2-transfer-check-") as tmp:
        root = Path(tmp).resolve()/"methods"
        root.mkdir()
        folder = stage(root)
        env = test_environment(root)

        def run(*argv, **options):
            cmd = [sys.executable, "-B", "-S", "-W", "error", "-X", "utf8", *argv]
            return subprocess.run(cmd, cwd=folder, env=env, check=True, stdin=subprocess.DEVNULL, **options)

        for subdir in (root/"tests/rsi", folder, folder/"observations"):
            run("-m", "unittest", "discover", "-s", str(subdir), "-q")
        run("balance.py", "--check")
        if args.replay is not None:
            result = run("rehearse_alerts.py", str(args.replay), stdout=subprocess.PIPE, text=True)
            summary = json.loads((folder/"rehearsal_followup.json").read_bytes())
            verify_replay(result.stdout, summary)
            print("Synthetic histories", summary["histories"], "decisions", summary["decisions"])


if __name__ == "__main__":
    main()
