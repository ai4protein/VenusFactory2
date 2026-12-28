"""Offline verification in a single process. No model or publication requests."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import unittest

HOME = Path(__file__).resolve().parent
ROOT = HOME.parents[2]
WHEEL = "ea762c3d29f4cca48d82df517b6d89fbce4db3107f9d78713e48cd321d5c9aa9"


def require(value):
    if not value:
        raise ValueError("Invalid audit input")


def fingerprint(path):
    return sha256(path.read_bytes()).hexdigest()


def snapshot():
    entries = (HOME/"bundle.txt").read_text("ascii").splitlines()
    require(entries[0]=="docs/rsi/revision-calibration")
    files = {}
    for name in entries:
        path = ROOT/name
        require(path.exists() and path.resolve().is_relative_to(ROOT))
        sources = path.rglob("*") if path.is_dir() else (path,)
        for item in sources:
            if not item.is_file() or "__pycache__" in item.parts:
                continue
            if item == HOME/"release.lock" or item.name=="README.md":
                continue
            require(item.resolve().is_relative_to(ROOT))
            if item.suffix not in (".json",".jsonl",".txt",".py",".md",".lock"):
                continue
            files[item.relative_to(ROOT).as_posix()] = fingerprint(item)
    return json.dumps(files,allow_nan=False,sort_keys=True,separators=(",",":")).encode()


def tests(wheel):
    require(fingerprint(wheel)==WHEEL)
    sys.path[:0] = [str(HOME),str(ROOT/"src"),str(HOME.parent/"screening-frame"),
                    str(wheel.resolve())]
    tests = unittest.defaultTestLoader.discover(str(HOME))
    import importlib.util
    script = ROOT/"tests/rsi/test_revision_calibration.py"
    spec = importlib.util.spec_from_file_location("revision_contract",script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    tests.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
    result = unittest.TextTestRunner().run(tests)
    require(result.wasSuccessful() and not result.skipped)


def audit():
    import reader_check
    reader_check.audit()
    import assess
    import costs
    import release
    import transitions
    from rounds import load, pack, sha
    lock = json.loads((HOME/"frozen.lock").read_bytes())
    logs = {}
    for role in ("development","calibration"):
        events = costs.read(role)
        require(events[-1]["stage"]=="complete")
        logs[role] = events[-1]["sha256"]
        opened = [r for r in events if r.get("stage")=="open"][-1]
        require(opened["part"]==role)
        release.authorize(role,opened["pins"])
        order = [r for r in events if r.get("stage")=="ranked"][-1]
        panel = load(role,logs[role])
        raw = [[ [pool[0] for pool in t] for t in journal] for journal in panel]
        require(sha(pack(raw))==order["orders"])
        assignment = [r for r in events if r.get("stage")=="allocation"][-1]
        require(assignment["pools"]==release.POOLS and assignment["selection"]==release.SELECTION)
    require(logs["development"]==lock["panel"])
    require(logs["calibration"]!=logs["development"])
    costs.main(False)
    assess.main(False)
    transitions.main(False)


def main(wheel,create):
    state = snapshot()
    path = HOME/"release.lock"
    if not create:
        require(state==path.read_bytes())
    tests(wheel)
    audit()
    require(snapshot()==state)
    if create:
        with path.open("xb") as f:
            f.write(state)
    require(state==path.read_bytes())
    print(fingerprint(path))


if __name__ == "__main__":
    require(len(sys.argv) in (2,3) and sys.argv[2:] in ([],["--create"]))
    main(Path(sys.argv[1]),bool(sys.argv[2:]))
