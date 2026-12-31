"""Separate the source mirror, authoring packets, ordered decisions and held outcomes."""
import json
import os
from pathlib import Path
import re
import sys

import rank_data as d
from rank_data import ROOT, digest, need, pack, p
from transport import write

BASE = ROOT.parents[3]
CORPUS = BASE / "literature-audit22"
SHARDS = CORPUS / "questions"
AUTHOR = CORPUS / "author"
LAUNCH = ROOT / "client.json"
TRAIN = ROOT / "teaching.lock"
WRITING = ROOT / "writing.lock"
ARCHIVE = ROOT / "writer_archive.lock"
DECIDE = ROOT / "decisions.lock"
SUPPORT = ROOT / "support.lock"
ACTIONS = ROOT / "actions.lock"
REPEAT = ROOT / "repeat.lock"
VERIFIED = ROOT / "verified.lock"
OPEN = ROOT / "endpoint.lock"
FINAL = ROOT / "effects.lock"
EARLY = ("fit", "wave1", "wave2", "wave3", "wave4")
INFO = ("CAPACITY.md", "capacity.py", "test_capacity.py", "ALLOCATION.md", "assignment.py",
        "test_assignment.py", "eligibility.lock", "assignment.lock", "EXPANSION.md",
        "extension.lock", "pooled_screen.lock", "pooled_assignment.py", "test_pooled_assignment.py",
        "pooled_assignment.lock", "pooled_capacity.json", "assignment.json", "QUESTIONS.md",
        "numeric_questions.py", "test_questions.py", "pooled_questions.lock", "sealed.json", "rebuilt.json")
DRIVER = ("paper_access.py", "early_release.py", "rank_data.py", "test_access.py")
PLAN = ("CONTROL.md", "WRITERS.md", "ANALYSIS.md", "policy_contrasts.py",
        "reference_walk.py", "batch_walk.py", "teaching.py", "proposal_book.py",
        "instructions.txt", "synthetic.json", "rehearsal.json", "synthetic_check.py",
        "rehearse.py", "test_policy_contrasts.py", "test_reference_walk.py",
        "test_batch_walk.py", "test_teaching.py")
COMMON = tuple(ROOT/z for z in (*INFO, *DRIVER, *PLAN))
EXTRA = (d.MODULE/"audit_policy.py", ROOT.parents[2]/"tests/rsi/test_audit_policy.py",
         ROOT.parent/"citation-feedback/transport.py", ROOT.parent/"citation-feedback/similarity.py",
         ROOT.parent/"heading-link/heading_review.py")
CODE = ROOT.parents[2]


def hexadecimal(val):
    return type(val) is str and re.fullmatch("[0-9a-f]{64}", val) is not None


def plain(path):
    need(isinstance(path, Path) and path.is_absolute() and not path.is_symlink())
    need(path.resolve() == path)
    return path


def read(path, token=None):
    raw = plain(path).read_bytes()
    if token is not None:
        need(hexadecimal(token) and digest(raw) == token)
    obj = json.loads(raw)
    need(pack(obj) == raw)
    return obj


def fp(path):
    return digest(plain(path).read_bytes())


def fixed(paths):
    paths = tuple(paths)
    need(len(paths) == len(set(paths)))
    return {p.relative_to(CODE).as_posix(): fp(p) for p in paths}


def clear(paths):
    for path in paths:
        need(not plain(path).exists())


def guard(reads=(), writes=(), folder=None, dispatch=None):
    """Whitelist the study inputs of each separate Python process."""
    reads = frozenset(map(plain, reads))
    writes = frozenset(map(plain, writes))
    if folder is not None:
        need(plain(folder) == AUTHOR)

    def check(path, saving):
        if path.name.endswith(".keys.json"):
            raise PermissionError("screening projections are unavailable")
        if not path.is_relative_to(BASE):
            return
        if folder is not None and path.is_relative_to(folder):
            return
        if path in writes:
            return
        if not saving and (path in reads or (path.is_relative_to(CODE) and path.suffix == ".py")):
            return
        raise PermissionError("unavailable at this phase")

    def audit(event, args):
        if event == "subprocess.Popen":
            if dispatch is None:
                raise PermissionError("no subprocess")
            return dispatch(*args)
        if event in ("os.system", "os.exec", "os.posix_spawn", "socket.connect", "socket.getaddrinfo"):
            raise PermissionError("no alternate transport")
        if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
            _, _, flags = args
            saving = bool((flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            path = Path(os.path.abspath(os.fsdecode(args[0])))
            check(path, saving)
            if path.is_relative_to(BASE):
                check(path.resolve(), saving)
    return audit


def phases(names):
    """Return only file names and digests already committed during numerical verification."""
    if isinstance(names, str):
        names = (names,)
    need(set(names) <= set(EARLY + ("support", "endpoint")))
    records = read(ROOT/"sealed.json")
    result = {}
    for name in names:
        subset = records["commitments"][name]
        need(1 <= len(subset) <= (1 if name in EARLY else 8))
        for i, (filename, pin) in enumerate(sorted(subset.items())):
            need(filename == f"questions_{name}_{i:02}.json" and hexadecimal(pin))
            result[ROOT/filename] = pin
    return result


def verify_set(names, private=False):
    files = phases(names)
    for local, pin in files.items():
        where = SHARDS/local.name if private else local
        need(fp(where) == pin)
    return files


def release(names):
    files = verify_set(names, private=True)
    clear(files)
    for path, pin in files.items():
        write(path, read(SHARDS/path.name, pin))
    return fixed(verify_set(names))


def ensure_no_late():
    clear((*phases("support"), *phases("endpoint"), SUPPORT, ACTIONS, REPEAT, VERIFIED, OPEN, FINAL))


def experiment_inputs():
    return dict(version=sys.version.split()[0], numpy=d.np.__version__,
                studies=fixed(COMMON+EXTRA), scale=p.UNIT, reciprocal=p.DEN)


def teaching(token):
    value = read(TRAIN, token)
    need(value["inputs"] == experiment_inputs())
    need(value["files"] == fixed(verify_set(EARLY)))
    return value


def numeric(name, token):
    info = read(ROOT/"sealed.json")
    need(info["method"] == token)
    result = []
    for f, pin in sorted(verify_set(name).items()):
        part = read(f, pin)
        need(part["name"] == name and part["method"] == token)
        result.extend(part["rows"])
    return result
