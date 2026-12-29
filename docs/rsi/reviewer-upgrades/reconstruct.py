"""Offline replay. No private-data or model-dispatch entry point is used."""
import importlib.util
from pathlib import Path
import subprocess
import sys
import unittest

from folds import HERE, ROOT, digest, need, pack, save
from gate_release import evaluate

LOCK = HERE/"release.lock"


def manifest():
    files = {}
    for rel in (HERE/"bundle.txt").read_text("ascii").splitlines():
        base = ROOT/rel
        need(base.exists() and base.resolve().is_relative_to(ROOT))
        for p in base.rglob("*") if base.is_dir() else (base,):
            if not p.is_file() or p == LOCK or p.name == "README.md":
                continue
            if p.suffix not in (".py", ".md", ".txt", ".json", ".jsonl", ".lock"):
                continue
            need(not p.is_symlink() and p.resolve().is_relative_to(ROOT))
            files[p.relative_to(ROOT).as_posix()] = digest(p.read_bytes())
    return files


def tests():
    suite = unittest.defaultTestLoader.discover(str(HERE))
    for name in ("review_signal", "review_allocation", "reviewer_history"):
        file = ROOT/f"tests/rsi/test_{name}.py"
        spec = importlib.util.spec_from_file_location("test_"+name, file)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
    outcome = unittest.TextTestRunner().run(suite)
    need(outcome.wasSuccessful() and not outcome.skipped)


if __name__ == "__main__":
    need(sys.argv[1:] in ([], ["--create"], ["--tests"]))
    files = manifest()
    if len(sys.argv) == 1:
        need(pack(files) == LOCK.read_bytes())
    tests()
    subprocess.run([sys.executable,"-B","-S","-E","-W","error","folds.py","--check"],
                   cwd=HERE, check=True)
    if sys.argv[1:] == ["--tests"]:
        need(files == manifest())
        print("development only", digest(pack(files)))
    else:
        evaluate("check", None)
        need(files == manifest())
        if len(sys.argv) == 2:
            save(LOCK, files)
        need(pack(files) == LOCK.read_bytes())
        print(digest(pack(files)))
