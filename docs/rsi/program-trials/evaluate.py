"""Portable numerical replication of all whole-program decisions."""
import argparse
from pathlib import Path

from experiment import BANK, PANEL, HERE, SRC, digest, need, pack, study
import effects


def methods():
    sources = [HERE/f for f in ("experiment.py","oracle.py","verify_paths.py","check_screen.py",
                                "effects.py","evaluate.py","PROTOCOL.md","bundle.txt")]
    sources += [SRC/"agent/scientist/evidence_lab"/f for f in (
        "active_screening.py","reading_editor.py","offline_replay.py","return_policy.py",
        "program_history.py","program_value.py")]
    sources += [HERE.parent/"selective-review"/f for f in ("independent.py","design_check.py")]
    return digest(pack({p.relative_to(SRC.parent).as_posix():digest(p.read_bytes()) for p in sources}))


def evaluate():
    before = methods()
    meta, rows = study()
    results = effects.report(meta, rows)
    need(methods()==before)
    files = dict()
    for b in range(13):
        selected = [row for row in rows if row["b"]==b]
        need(len(selected)==393)
        files[f"block{b:02}.json"] = pack(selected)
    files["programs.json"] = pack(meta)
    files["summary.json"] = pack(results)
    lock = dict(methods=before, panel=PANEL, programs=BANK,
                outputs={name:digest(raw) for name,raw in files.items()})
    files["screen.lock"] = pack(lock)
    return files, results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--save", nargs=2, metavar=("METHODS","NEW_DIRECTORY"))
    group.add_argument("--pin", action="store_true")
    args = parser.parse_args()
    if args.pin:
        print(methods())
        return
    if args.save:
        signature, destination = args.save
        out = Path(destination).resolve()
        need(not out.exists() and signature==methods() and SRC.parent not in (out,*out.parents))
    files, results = evaluate()
    if args.save:
        out.mkdir()
        for name, raw in files.items():
            with (out/name).open("xb") as f:
                f.write(raw)
    else:
        for name, raw in files.items():
            need((HERE/name).read_bytes()==raw)
    print(results["budget"])
    print(results["passed"])
    print(digest(files["screen.lock"]))


if __name__=="__main__":
    main()
