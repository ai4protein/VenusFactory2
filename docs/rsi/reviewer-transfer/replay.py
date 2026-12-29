"""Check the receipt chain and all released evidence, offline."""
import importlib.util
import subprocess
import sys
import unittest

from frame import HERE, need, pack, digest, save
from unlock import ROOT, run

FILE = HERE / "release.lock"


def tests():
    suite = unittest.defaultTestLoader.discover(str(HERE))
    sys.path.insert(0, str(ROOT / "src"))
    for name in ("review_allocation", "reviewer_history"):
        path = ROOT / f"tests/rsi/test_{name}.py"
        spec = importlib.util.spec_from_file_location("test_" + name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(mod))
    result = unittest.TextTestRunner().run(suite)
    need(result.wasSuccessful() and not result.skipped)


def manifest():
    listed = (HERE / "bundle.txt").read_text("ascii").splitlines()
    files = {}
    for line in listed:
        source = ROOT / line
        need(source.exists() and source.resolve().is_relative_to(ROOT))
        for path in source.rglob("*") if source.is_dir() else (source,):
            if not path.is_file() or path == FILE or path.name == "README.md":
                continue
            if path.suffix not in (".py", ".txt", ".json", ".jsonl", ".md", ".lock"):
                continue
            need(path.resolve().is_relative_to(ROOT))
            files[path.relative_to(ROOT).as_posix()] = digest(path.read_bytes())
    return files


if __name__ == "__main__":
    need(sys.argv[1:] in ([], ["--create"]))
    initial = manifest()
    if len(sys.argv) == 1:
        need(pack(initial) == FILE.read_bytes())
    tests()
    subprocess.run([sys.executable, "-B", "-E", "-S", "-W", "error", "pilot.py", "--check"],
                   cwd=HERE, check=True)
    run("check")
    need(initial == manifest())
    if len(sys.argv) == 2:
        save(FILE, initial)
    need(pack(initial) == FILE.read_bytes())
    print(digest(pack(initial)))
