"""Fixed file sets and write-once receipts for the journal evaluation."""

import json
import os
from pathlib import Path
import re
import sys

import eval_inputs as ei
from eval_inputs import HOME, HERE, ARMS, BLOCKS, IDS, blind, study
from transport import digest, need, pack

BASE = HOME.parents[2]
PROTOCOL = HOME / "evaluation.lock"
PACKET = HOME / "late_packet.json"
SUPPORT = HOME / "support.lock"
OUTLINE = HOME / "actions.json"
STRIPPED = HOME / "stripped.lock"
ACTIONS = HOME / "actions.lock"
TERMINAL = HOME / "terminal.lock"
FINDINGS = HOME / "outcomes.json"
RESOURCES = HOME / "resources.json"
PHASES = (study.FIRST, study.NEXT)
DRAFTS = tuple(study.files(p)[3] for p in PHASES)
CHOICES = (
    "menus.jsonl",
    *(n for b in BLOCKS for n in (f"choices_{b}.jsonl", f"ratings_{b}.jsonl")),
    "omissions.json",
    "authority.json",
)
MEASURES = (
    "ranks.json",
    "points.jsonl",
    "estimates.json",
    "deletions.json",
    "subgroups.json",
    "descriptive.json",
    "terminal_errors.json",
    "claims.json",
    "exposure.json",
    "fixed.json",
    "omission.json",
    *(f"utilities_{i}.jsonl" for i in BLOCKS),
)
RESULTS = tuple(HOME / file for file in MEASURES)
OPTIONS = tuple(HOME / file for file in CHOICES)
MASKED = (HOME / "support.json", HOME / "extra.json")
LATE = (HOME / "test.json", TERMINAL)
BEYOND = (HOME / "unused.json",)
BEFORE_TRUTH = (*OPTIONS, OUTLINE, STRIPPED, ACTIONS)
FINAL = (*RESULTS, FINDINGS)
ALL_LATE = (PROTOCOL, *MASKED, SUPPORT, PACKET, RESOURCES, *BEFORE_TRUTH, *LATE, *BEYOND, *FINAL)


def absent(paths):
    need(
        all(not p.is_symlink() and p.resolve() == p.absolute() and not p.exists() for p in paths),
        "file already present",
    )


def file_hash(path):
    return digest(blind.plain(path).read_bytes())


def fixed(paths, root=HOME):
    paths = tuple(paths)
    need(len(paths) == len(set(paths)))
    return {p.relative_to(root).as_posix(): file_hash(p) for p in paths}


def payload(name, content):
    need(name.endswith((".json", ".lock", ".jsonl")) and Path(name).name == name)
    if name.endswith(".jsonl"):
        need(type(content) in (list, tuple) and content)
        data = b"".join(map(pack, content))
    else:
        data = pack(content)
    need(0 < len(data) < 6_000_000 and data.isascii() and b"\r" not in data)
    need(
        not re.search(
            rb'"(?:raw|id|username|answer|prompt|title|article|journal|doi|pmid|abstract)"\s*:\s*"',
            data,
        )
    )
    need(
        not re.search(
            rb"(?:sk-[a-zA-Z0-9_-]{25,}|olp_[a-zA-Z0-9]{18,}|ghp_[0-9a-zA-Z]{20,}|Bearer [A-Za-z0-9_-]{25,})",
            data,
        )
    )
    return data


def deposit(path, data, check=False):
    """No replacement even after a crash or mismatch."""
    need(blind.plain(path).is_absolute())
    if not check:
        absent([path])
        with path.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    need(blind.plain(path).read_bytes() == data, "different bytes " + path.name)
    return digest(data)


def receipt(path, obj, check=False):
    return deposit(path, payload(path.name, obj), check)


def table(path):
    data = blind.plain(path).read_bytes()
    rows = [json.loads(v) for v in data.splitlines()]
    need(data == payload(path.name, rows))
    return rows


def require_key(path, key):
    need(blind.f.hexadecimal(key) and file_hash(path) == key, "unauthorized stage")
    return blind.load(path)


def sources():
    """Bind every Python file, analysis specification and input used to assign eligibility."""
    own = sorted(HERE.glob("*.py"))
    need(
        {p.name for p in own}
        >= {
            "eval_journal.py",
            "eval_archive.py",
            "eval_scoring.py",
            "eval_isolation.py",
            "eval_inputs.py",
            "eval_alt_policy.py",
            "eval_alt_paths.py",
            "eval_alt_values.py",
            "eval_alt_sampling.py",
            "eval_alt_ranks.py",
            "eval_strata.py",
            "test_eval_reference.py",
        }
    )
    parent = HOME.parent / "linkage-scale"
    upstream = (
        parent / "scale_governance.py",
        parent / "scale_effects.py",
        parent / "scale_recount.py",
        parent / "scale_cohort.py",
    )
    corpus = [
        HOME / n
        for n in (
            "design.lock",
            "design.json",
            "reconstruction.json",
            "capacity.json",
            "early.json",
            "teacher.json",
            "panels.json",
            "launch.json",
            "transfer.lock",
            "successor.lock",
            "transfer_archive.lock",
            "successor_archive.lock",
            "transfer_packet.json",
            "successor_packet.json",
        )
    ]
    packages = [path for p in PHASES for path in study.files(p)]
    policy = [HOME / "DECISIONS.md", HOME / "WRITERS.md", HOME / "IDENTITY.md", HOME / "SAMPLE.md"]
    files = (
        *own,
        HERE / "EVALUATION.md",
        HERE / "STRATA.md",
        HERE / "strata.json",
        *upstream,
        *corpus,
        *packages,
        *policy,
    )
    return fixed(files, BASE)


def specification(scope):
    ei.scope_check(scope)
    return dict(
        name="journal-transfer",
        files=sources(),
        scope=scope,
        blocks=8,
        arms=list(ARMS),
        targets=len(IDS),
        controls=10,
        slots=24,
        rankers=8,
        fit=20,
        adaptation=[6] * 4,
        authorized=list(ei.allowed(scope)),
        family=57,
        alpha=[1, 1140],
        draws=50000,
        seed=729053,
        scoring_queries=4 * len(IDS),
        endpoints=list(MEASURES),
        choices=list(CHOICES),
    )


def protocol(key=None):
    data = blind.load(PROTOCOL) if key is None else require_key(PROTOCOL, key)
    need(pack(data) == pack(specification(data["scope"])), "frozen sources")
    return data["scope"]


def authorize(protocol_bytes, requested):
    """Verify a new evaluator's exact inputs before the cold calculation."""
    scope = protocol_bytes["scope"]
    ei.scope_check(scope)
    need(len(IDS) == protocol_bytes["targets"] and protocol_bytes["arms"] == list(ARMS))
    need(set(protocol_bytes["choices"]) == set(CHOICES))
    required = fixed((*DRAFTS, *sorted(HERE.glob("*.py"))), BASE)
    need(all(protocol_bytes["files"].get(k) == v for k, v in required.items()))
    need(
        set(
            k
            for k in protocol_bytes["files"]
            if k.startswith(HERE.relative_to(BASE).as_posix() + "/") and k.endswith(".py")
        )
        == {p.relative_to(BASE).as_posix() for p in HERE.glob("*.py")}
    )
    need(requested["scope"] == scope and requested["method"] == digest(pack(protocol_bytes)))
    need(requested["packet"] == file_hash(PACKET))
    return scope


def lockdown(readable, writable=()):
    """Reject protected input on file open, even if a caller accidentally requests it."""
    blind.prevent_private()
    allow = {blind.plain(p) for p in readable}
    destinations = {blind.plain(p) for p in writable}

    def audit(event, args):
        if event in {"subprocess.Popen", "os.system", "socket.connect", "socket.getaddrinfo"}:
            raise PermissionError("offline decision replay")
        if event != "open":
            return
        src, mode, flags = args
        if not isinstance(src, (str, bytes, os.PathLike)):
            raise PermissionError("unexpected file descriptor")
        p = Path(os.path.abspath(os.fsdecode(src)))
        if p not in allow and p not in destinations:
            raise PermissionError("outside the replay input")
        if flags & (os.O_RDWR | os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_TRUNC):
            if p not in destinations or not flags & os.O_EXCL:
                raise PermissionError("no replacement")

    sys.addaudithook(audit)


def outline(scope, blobs):
    need(list(blobs) == list(CHOICES))
    return dict(scope=scope, method=file_hash(PROTOCOL), support=file_hash(SUPPORT), files=blobs)


def stripped_record(scope, key):
    return dict(
        scope=scope,
        method=file_hash(PROTOCOL),
        packet=file_hash(PACKET),
        bytes_match=key,
        inputs=fixed((*DRAFTS, PROTOCOL, SUPPORT, PACKET)),
        outputs=len(CHOICES),
        visible_targets=len(IDS),
        terminal_matrices=0,
    )


def audit_record(scope, key):
    return dict(
        scope=scope,
        method=file_hash(PROTOCOL),
        original=key,
        recalculation=file_hash(STRIPPED),
        choices=fixed(OPTIONS),
        checks=dict(
            algorithm=True,
            method_selection=True,
            authority=True,
            comparators=True,
            alternatives=True,
            histories=24,
            blocks=8,
            components=len(IDS),
        ),
    )
