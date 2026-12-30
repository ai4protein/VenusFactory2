"""Immutable data splits, source receipts and read boundaries for the external test."""

import json
import os
import sys
from pathlib import Path

import assignment as allocation

# isort: split
# The preceding module registers the frozen evaluators before import.
import eval_archive as archive
import eval_inputs as inputs
import origin_audit as old
from transport import digest, need, pack

HOME = allocation.HERE
REPO = old.DEPOT
ROOT = REPO.parent
PRIVATE = ROOT / "frozen-journals-external-positions"
TOTAL = 256
ORDERS = tuple(range(TOTAL))
BATCHES = tuple(tuple(range(i, i + 6)) for i in range(0, 24, 6))
TARGETS = tuple(range(24, TOTAL))
PHASES = ("visible", "terminal")
DIM = 12
COUNT = {"visible": 3168, "terminal": 928}
COLUMNS = tuple(range(8)), (0, 1, 2, 3, 5, 6, 7, 8)
REQUIRED = (
    "origin_audit.py",
    "assignment.py",
    "external_protocol.py",
    "external_sample.py",
    "external_review.py",
    "external_rank.py",
    "external_policy.py",
    "external_price.py",
    "external_flow.py",
    "external_rehearsal.py",
    "test_external.py",
)
POLICY = tuple(HOME / k for k in archive.CHOICES)
OUTPUT = tuple(HOME / k for k in archive.MEASURES)
PLAN = HOME / "methods.lock"
MASK = HOME / "commitments.json"
REVIEW = HOME / "reconstruction.lock"
PACKET = HOME / "numeric.json"
OBS = HOME / "support.lock"
ACTIONS = HOME / "choices.lock"
COLD = HOME / "cold.lock"
CHECKED = HOME / "verified.lock"
RELEASE = HOME / "terminal.lock"
FINAL = HOME / "results.lock"


def shards(phase):
    need(phase in PHASES)
    return tuple(HOME / f"{phase}_{i}.jsonl" for i in range(8))


def vertices(phase):
    need(phase in PHASES)
    for j in ORDERS:
        for s in range(2):
            for q in range(8):
                hidden = j in TARGETS and s == 1 and q >= 4
                if hidden == (phase == "terminal"):
                    yield (j, s, q)


def assert_clear(paths):
    for p in paths:
        need(not p.exists() and not p.is_symlink() and p.resolve() == p.absolute(), "existing " + p.name)


def fixed(paths):
    paths = tuple(paths)
    need(len(set(paths)) == len(paths))
    return {p.relative_to(REPO).as_posix(): old.pin(p) for p in paths}


def store(path, blob, replay=False):
    need(path.parent == HOME or path.parent == PRIVATE)
    need(path.resolve() == path.absolute() and not path.is_symlink())
    if not replay:
        assert_clear([path])
        with path.open("xb") as file:
            file.write(blob)
            file.flush()
            os.fsync(file.fileno())
    need(old.pin(path) == digest(blob), "inconsistent " + path.name)
    return digest(blob)


def write(path, item, replay=False):
    return store(path, archive.payload(path.name, item), replay)


def read(path):
    need(path.parent == HOME or path.parent == PRIVATE or path.parent == old.ORIGIN)
    need(path.is_file() and not path.is_symlink() and path.resolve() == path.absolute())
    data = path.read_bytes()
    lines = path.suffix == ".jsonl"
    obj = [json.loads(row) for row in data.splitlines()] if lines else json.loads(data)
    need(data == (b"".join(map(pack, obj)) if lines else pack(obj)))
    return obj


def require(path, key):
    need(inputs.blind.f.hexadecimal(key) and old.pin(path) == key, "receipt mismatch")
    return read(path)


def prevent(files, destinations=(), allow_source=False):
    """Limit one process to named paths. Numerical readers cannot open raw projections."""
    old.sealed()
    files, destinations = frozenset(files), frozenset(destinations)
    need(all(p.is_absolute() and p.resolve() == p.absolute() for p in files | destinations))
    need(not destinations.intersection(files))
    if allow_source:
        allocation.prior.identity_only()

    def allow(path, writing):
        if writing:
            if path not in destinations:
                raise PermissionError("unlisted output")
        elif path in files or path in destinations:
            return
        elif path.is_relative_to(REPO) and path.suffix == ".py":
            return
        elif path.is_relative_to(ROOT):
            if allow_source and not path.is_relative_to(HOME) and not path.is_relative_to(PRIVATE):
                return
            if path.parts[len(ROOT.parts) : len(ROOT.parts) + 1] == ("bib-next",):
                if path.is_relative_to(ROOT / "bib-next" / "deps") and not writing:
                    return
            raise PermissionError("unlisted study input")
        elif path.is_relative_to(REPO.parent.parent):
            raise PermissionError("unlisted workspace input")

    def guard(event, args):
        if event in {
            "subprocess.Popen",
            "os.system",
            "os.posix_spawn",
            "os.exec",
            "socket.connect",
            "socket.getaddrinfo",
            "os.remove",
            "os.rename",
        }:
            raise PermissionError("offline verification")
        if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
            name, _, flags = args
            writing = bool((flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC))
            p = Path(os.path.abspath(os.fsdecode(name)))
            allow(p, writing)
            if p.is_relative_to(ROOT):
                allow(p.resolve(), writing)

    sys.addaudithook(guard)


def fixed_input():
    original = old.ORIGIN
    return (
        allocation.PANEL,
        allocation.PILOT,
        HOME / "SAMPLE.md",
        HOME / "ORIGIN.md",
        HOME / "ANALYSIS.md",
        HOME / "client_comparison.json",
        HOME / "origin_counts.json",
        HOME / "version_probe.txt",
        original / "capacity.json",
        original / "launch.json",
        original / "transfer.lock",
        original / "transfer_archive.lock",
        *(original / ("transfer_" + name) for name in old.FROZEN),
        original / "panels.json",
        original / "sample.lock",
        original / "identity.lock",
        original / "frame.json",
        original / "feasibility.json",
    )


def sources():
    folders = [
        "journal-generalization",
        "journal-evaluation",
        "journal-transfer",
        "linkage-scale",
        "citation-feedback",
        "citation-handoff",
        "heading-link",
        "catalog-review",
        "decision-updaters",
        "reviewer-upgrades",
    ]
    code = {p for f in folders for p in (HOME.parent / f).glob("*.py")}
    lab = REPO / "src" / "agent" / "scientist"
    code.update((lab / "evidence_lab").glob("*.py"))
    code.add(lab / "__init__.py")
    loaded = {
        Path(m.__file__).resolve()
        for m in tuple(sys.modules.values())
        if getattr(m, "__file__", None) and str(m.__file__).endswith(".py")
    }
    need({p for p in loaded if p.is_relative_to(REPO)} <= code)
    need({HOME / k for k in REQUIRED}.issubset(code))
    return sorted(code)


def provenance():
    need(old.receipt().encode("ascii") == (HOME / "origin_counts.json").read_bytes())
    need(old.pin(old.ORIGIN / "capacity.json") == old.BETA)
    need(old.pin(old.ORIGIN / "panels.json") == old.ROSTER)
    record = read(allocation.PANEL)
    need(record["basis"] == allocation.basis() and record["origin"] == old.ROSTER)
    need([len(record["positions"]), len(record["strata"])] == [TOTAL, TOTAL])
    need(len(TARGETS) == 232 and sum(COUNT.values()) == TOTAL * 16)
    need(all(len(set(vertices(k))) == COUNT[k] for k in PHASES))
    return {
        "cohort": "external-journal-articles-v1",
        "code": fixed(sources()),
        "files": fixed(fixed_input()),
        "planned": {
            "history_count": 24,
            "generations": 4,
            "blocks": 8,
            "adaptation": 24,
            "targets": 232,
            "assigned": COUNT,
            "denominator": 57,
            "estimable": 53,
            "draws": 50000,
            "seed": 729053,
        },
    }


def authenticate(key):
    spec = require(PLAN, key)
    need(pack(spec) == pack(provenance()), "method or source changed")
    return key


def plan():
    targets = (
        PLAN,
        PRIVATE,
        MASK,
        REVIEW,
        PACKET,
        OBS,
        ACTIONS,
        COLD,
        CHECKED,
        RELEASE,
        FINAL,
        *shards("visible"),
        *shards("terminal"),
        *POLICY,
        *OUTPUT,
    )
    assert_clear(targets)
    prevent(fixed_input(), [PLAN])
    key = write(PLAN, provenance())
    need(authenticate(key) == key)
    return key
