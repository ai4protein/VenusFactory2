"""Reuse the dated audit and example programs with a checked study and archive location."""
import argparse
import ast
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import prepare
from intake import HERE, ROOT, PRIOR, need, read, rename
from prepare import fingerprint, manifest


SOURCES = {
    "check_examples.py": "a1b9067789a9f8a14ee960ae4fa9e15aae5f98d3623acbf4fed732a2255b281b",
    "check_pipeline.py": "a890f951612827960d5bc1a3a50d0c95b3306dc249d41cd8db68ea4c2c6bb6e9",
    "pace.py": "5f31a5ea24f6f76c655d186f57860bb1c44824e0e57f551564cc2a61590827cd",
    "read_pace.py": "703e94c4f147df051b15b5f8934d55cf51e1e851cd58de03faf196ff3689a710",
    "PACE.md": "6077be955e04ed7c232ae63c6fc3986d8a8e1741655cd506290ce377c4bd5255",
}
METHODS = "d806f8c6731b81efe5e18c7633814f6cb762b8f9df9e3b6b4d56e6c075fc14d7"
SIMULATION = "4653c4be9b0c306d11a0837dd9464a88c51689610443fd6770fe8795df58afcd"
REPLAY = "0fe124df176108736a207f86882ebc9c500e48d04137dc1fa1c0f5488c3fb678"


def once(text, old, new, count=1):
    need(text.count(old) == count, "Different runner input")
    return text.replace(old, new)


def script(name):
    """The numerical routines and synthetic cases are inherited unchanged."""
    data = read(PRIOR/name, SOURCES[name])
    if name == "PACE.md":
        return data
    if name in ("check_examples.py", "pace.py", "read_pace.py"):
        data = rename(data, (1, 1, 0))
    text = data.decode("utf8")
    if name == "check_examples.py":
        text = once(text, prepare.BASE, METHODS)
        text = once(text, "f698ae41f475eeae84632f736ce7ea8c5771922fa8d66e018d94c83c55f91b19", SIMULATION)
        text = once(text, "c9addb47fe28fc6a1c2f2826d0dfc2374b2617e1d3210631da564e62ccafb10b", REPLAY)
        text = once(text, "prepare.checked(", "prepare.read(")
    if name == "check_pipeline.py":
        text = once(text, "VF2_TRANSFER_CACHE", prepare.REPORT, 2)
        # The builder and the older forecast library each have an intake.py.
        # Keep all builder imports in the parent. The child must start with
        # only the helper folder and the assembled study on its search path.
        header = (
            "HERE = Path(__file__).resolve().parent\n"
            f"STUDY = Path({prepare.STUDY.as_posix()!r})\n\n\n"
            "def need(condition, reason):\n"
            "    if not condition:\n"
            "        raise ValueError(reason)"
        )
        text = once(text, "import check_examples\nfrom prepare import HERE, STUDY, need", header)
        text = once(text, "def run(parent, workers):",
                    "def run(parent, workers):\n    import check_examples\n")
    ast.parse(text, filename=name)
    return text.encode("utf8")


def export(destination, verify=False):
    need(destination.resolve() == destination and destination.is_dir(), "Absolute directory required")
    need(not destination.is_relative_to(ROOT) and not ROOT.is_relative_to(destination), "Separate directories")
    need(verify or not any(destination.iterdir()), "Use an empty output directory")
    need(prepare.HERE == HERE and fingerprint(manifest(prepare.inputs())) == METHODS, "Method tree")
    read(HERE/"simulation_followup.json", SIMULATION)
    read(HERE/"rehearsal_followup.json", REPLAY)
    for name in SOURCES:
        dest = destination/name
        data = script(name)
        if not verify:
            with dest.open("xb") as f:
                need(f.write(data) == len(data), "Short write")
        need(read(dest) == data, "Changed method "+name)
    need({f.name for f in destination.iterdir()} == set(SOURCES), "Unrecognized program")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("check", choices=("examples", "replay", "pipeline", "tools"))
    cli.add_argument("--workers", default="2", choices=tuple("123456"))
    cli.add_argument("--directory", type=Path)
    cli.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    need(__debug__ and sys.dont_write_bytecode, "Use python -B with assertions enabled")
    if args.check == "tools":
        need(args.directory is not None, "Specify a directory")
        export(args.directory, args.verify)
        print("Verified", len(SOURCES), "support files")
        return
    need(args.directory is None and not args.verify, "Unexpected tool arguments")
    with TemporaryDirectory(prefix="revision-review-") as tmp:
        scripts = Path(tmp).resolve()
        export(scripts)
        export(scripts, True)
        entry = scripts/("check_pipeline.py" if args.check == "pipeline" else "check_examples.py")
        argv = {"examples": [], "replay": ["--replay", args.workers], "pipeline": ["--workers", args.workers]}
        sys.argv = [str(entry), *argv[args.check]]
        runpy.run_path(str(entry), run_name="__main__")


if __name__ == "__main__":
    main()
