"""Assemble the unchanged decision experiment for a new pair of preprint feeds."""
import argparse
import ast
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import intake
from intake import HERE, ROOT, PRIOR, STUDY, need, read, sha


PREPARER = "56f9c550c6b157d7eeca08ca0970daf5a463e6317665d28d53e6487a60441c88"
BASE = "0db30f8d3339f2cb66aa4ca948d4ca30befcb52b615b7b9806fee4b4803fe7ab"
STOPPED = "8b653a09abef4ab327752c60fd205c97960c49268b980189d928d6d897201f73"
FROZEN = {
    "SAMPLING.md": "d721b6762e6ba0471f7c7ef73cbed2ed9055ef55c08c4ea0f48b3095065264a9",
    "PRIOR.md": "cc85a3b50c74fe450f1f2c40adcf45fb540ee453b809f38bd1208994ca857fb2",
    "history.json": "6138b6e186ec52532c387cd4892c8c37fd5f03e6e56e4e1ded30e3480a83e4fd",
    "intake.py": "320ba86910b1000213e8be39a131b5926537d95299fb1cf6a6358c5c2fd49293",
}
REPORT = "VF2_REVIEW_CACHE"
OLD_KEYS = '{"window", "matched"}'
ALL_KEYS = '{"window", "matched", "chronology"}'


def manifest(files):
    return {n.as_posix(): sha(data) for n, data in files.items()}


def fingerprint(index):
    return sha(json.dumps(index, sort_keys=True, separators=(",", ":")).encode("ascii"))


def previous():
    """Load only the earlier public method list. Its combined digest excludes all later outcomes."""
    path = PRIOR/"prepare.py"
    read(path, PREPARER)
    spec = spec_from_file_location("previous_calendar", path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    files = module.inputs()
    need(fingerprint(manifest(files)) == BASE, "Previous methods changed")
    return files


def replacements():
    """Each substitution is made once on a checked source, before an isolated run."""
    old = {"SAMPLING.md": "82f75130b5fdce4b3063c213f0ee154326916362f721b0803de467db1e3571d2",
           "PRIOR.md": "fb6d525a781575b844248ff7d022757a857e4e547187894d8169d352e4c7beba",
           "history.json": "374524a6cd258dabce4ee01821b67cc316d0aa5d4064525017eb65e050a8a83a"}
    return {
        "WRITING.md": [("four bioinformatics waves", "four immunology waves")],
        "alias_bridge.py": [("len(inventories) == 24", "len(inventories) == 25")],
        "test_alias_bridge.py": [("range(24)", "range(25)"), ("len(tables), 24", "len(tables), 25")],
        "screen.py": [(old[k], FROZEN[k]) for k in ("SAMPLING.md", "PRIOR.md")] + [
            ('len(tables) == 24', 'len(tables) == 25'), (OLD_KEYS, ALL_KEYS)],
        "intake_readback.py": [
            ("len(frequencies) == 24", "len(frequencies) == 25"), (OLD_KEYS, ALL_KEYS)],
        "test_intake_readback.py": [
            ('"matched": 1}', '"matched": 1, "chronology": 1}'),
            ('("direct", 25)', '("direct", 26)'), ("range(24)", "range(25)")],
        "alert_protocol.py": [
            ("VF2_TRANSFER_CACHE", REPORT),
            (old["history.json"], FROZEN["history.json"]),
            ('"prepare.py", "inherited.json",',
             '"prepare.py", "inherited.json",\n    "intake.py", "preflight.py", "test_preflight.py",'),
            ("[STOPPED, PRIOR]", f'[STOPPED, PRIOR, "{STOPPED}"]'),
            ('len(set(history["all_sources"])) == 24', 'len(set(history["all_sources"])) == 25'),
            ("len(hits) == 24", "len(hits) == 25"), (OLD_KEYS, ALL_KEYS)],
        "test_delivery.py": [("VF2_TRANSFER_CACHE", REPORT)],
        "issue.py": [
            ("from source import AREA", "from source import AREA\nimport preflight"),
            ("        need(client.binary(Path(gate.exe)) == settings",
             "        preflight.check(gate, meter.delivery, h.w.p.FIELDS, (client.a.BASE, directory.parent.parent))\n"
             "        need(client.binary(Path(gate.exe)) == settings")],
    }


def inputs():
    need(Path(intake.__file__).resolve() == HERE/"intake.py", "Different intake module")
    local = {name: read(HERE/name, digest) for name, digest in FROZEN.items()}
    old = json.loads(read(PRIOR/"interruption.json", STOPPED))
    recent = json.loads(local["history.json"])["excluded"][-1]
    contact = old["contact"]
    need(old["launched"] == old["scored"] == 0 and old["reserved"] == 3,
         "Unexpected previous disposition")
    need(recent == dict(name="chronology", works=contact["works"], items=contact["aliases"],
                        sha256=contact["inventory"], query=contact["query"], record=STOPPED),
         "Missing historical contact")
    local.update(intake.files())
    for name in ("prepare.py", "preflight.py", "test_preflight.py"):
        local[name] = read(HERE/name)

    earlier = PRIOR.relative_to(ROOT)
    files = {}
    changes = replacements()
    for path, data in previous().items():
        if not path.is_relative_to(earlier):
            need(not path.is_relative_to(STUDY), "Unexpected inherited location")
            files[path] = data
            continue
        name = path.relative_to(earlier).as_posix()
        if name in local:
            continue
        if name == "test_identity.py":
            data = intake.rename(data, (8, 4, 0))
        if name in changes:
            text = data.decode("utf8")
            for old, new in changes.pop(name):
                need(text.count(old) == 1, "Unexpected content in "+name)
                text = text.replace(old, new)
            data = text.encode("utf8")
        if name.endswith(".py"):
            ast.parse(data, filename=name)
        files[STUDY/name] = data
    need(not changes, "Unused substitutions")
    files.update({STUDY/name: data for name, data in local.items()})
    return files


def stage(root, verify=False):
    need(root.is_absolute() and root.resolve() == root and root.is_dir(), "Use a real directory")
    need(not root.is_relative_to(ROOT) and not ROOT.is_relative_to(root), "Use separate directories")
    need(verify or not any(root.iterdir()), "Use an empty directory")
    files = inputs()
    for relative, data in sorted(files.items()):
        dest = root/relative
        need(dest.resolve() == dest and root in dest.parents, "Unexpected destination")
        if not verify:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as f:
                need(f.write(data) == len(data), "Short write")
        need(read(dest) == data, "Different file "+relative.name)
    need({f.relative_to(root) for f in root.rglob("*.py")} == {p for p in files if p.suffix == ".py"},
         "Unexpected module")
    return manifest(files)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    fingerprinted = stage(args.directory, args.verify)
    print("Method files", len(fingerprinted), fingerprint(fingerprinted))
