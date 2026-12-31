"""Verify the public numerical release, without writing results or invoking a model."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
MARKER = b"Artificial fixture. No original records or actual client requests. Not a scientific result.\n"
COMMANDS = (
    ("writer_review.py", "--public", "writer_archive.lock"),
    ("public_replay.py", "--batched", "verified.lock", "hybrids_verified.lock"),
    ("public_replay.py", "--scalar", "verified.lock", "hybrids_verified.lock"),
    ("outcome_analysis.py", "--check", "effects.lock"),
    ("outcome_analysis.py", "--replay", "effects.lock"),
    ("mechanism_tables.py", "--check", "mechanisms.lock"),
)


def require(value):
    if not value:
        raise ValueError("public verification failed")


def inputs(args, root):
    require(len(args) == 2 and args[0] in ("--fixture", "--study"))
    require(bool(re.fullmatch(r"[a-f0-9]{64}", args[1])))
    marker = root / "SYNTHETIC.txt"
    require(not marker.is_symlink() and marker.exists() == (args[0] == "--fixture"))
    if marker.exists():
        require(marker.read_bytes() == MARKER)
    values = {}
    for filename, _, *keys in COMMANDS:
        for name in [filename, *keys]:
            path = root/name
            require(path.is_file() and not path.is_symlink() and path.resolve() == path)
            values[name] = sha256(path.read_bytes()).hexdigest()
    require(args[1] == values["mechanisms.lock"])
    info = json.loads((root/"mechanisms.lock").read_bytes())
    require(info["primary"] == values["effects.lock"])
    require(info["replay"] == values["hybrids_verified.lock"])
    require(info["blocks"] == 12)
    return values


def run(args):
    pins = inputs(args, ROOT)
    import numpy
    require(numpy.__version__ == "2.5.5")
    env = {k: os.environ[k] for k in ("PATH", "WINDIR", "SYSTEMROOT", "TEMP", "TMP")
           if k in os.environ}
    env.update(PYTHONPATH=str(Path(numpy.__file__).resolve().parents[1]),
               PYTHONUTF8="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    print("verifying", args[0][2:], args[1], flush=True)
    for file, option, *keys in COMMANDS:
        print(file, option, flush=True)
        command = [sys.executable, "-B", "-S", "-W", "error", "-u", file, option]
        command.extend(pins[key] for key in keys)
        subprocess.run(command, cwd=ROOT, stdin=subprocess.DEVNULL, env=env, check=True)
    require(pins == inputs(args, ROOT))
    print("verified", args[0][2:], len(COMMANDS), "processes", args[1])


if __name__ == "__main__":
    run(sys.argv[1:])
