"""Allow named numerical inputs only, and bind interventions to their source decisions."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys

import numpy.ma  # noqa: F401  Load before applying the file guard.
from intervention import HERE, SOURCE as A, TRANSFER as B, data, need

ROOT = HERE.parents[2]
WRITING = "7a9bb78e87877880703b33bb241343ae00c4a36dc81a6e0d53011ded2c239769"
SUPPORT = "322aa7d597ee530c49ac330dd396470a6f0f2adb25a9fafbc2bd2914cfa9b219"
PROJECTION = "7f16d31527689824ad827504f4f30883e11c0f862c76acf88e56245f398bf717"
SERIES = tuple(HERE/f"decisions_{n:02d}.json" for n in range(12))
CHOICES = HERE/"choices.lock"
PROOF = HERE/"replayed.lock"
RESULT = HERE/"results.lock"
RELEASE = ROOT/"src/agent/scientist/evidence_lab/audit_policy.py"
LOGIC = (
    RELEASE, HERE.parent/"citation-feedback/transport.py",
    *(A/f"{s}.py" for s in ("batch_walk", "decision_tracks", "independent_score",
                            "outcome_data", "policy_contrasts", "proposal_book",
                            "rank_data", "reference_walk", "teaching")),
    B/"catalogue.py", B/"method_order.py",
    *(HERE/f for f in ("PLAN.md", "records.py", "intervention.py", "direct_credit.py",
                       "prechoice.py", "assessment.py", "results.py", "readback.py")),
)
ROUTES = tuple(B/f"route_{g}_{k:02d}.json" for g in ("proteomics", "classes") for k in range(12))
PREVIOUS = (
    *(A/name for name in ("writer_archive.lock", "writing.lock", "teaching.lock", "drafts.json",
                          "sealed.json", "questions_fit_00.json", "decisions.lock", "support.lock",
                          "actions.lock", "repeat.lock", "verified.lock")),
    *(A/f"questions_support_{k:02d}.json" for k in range(4)),
    *(A/f"track_{k:02d}.json" for k in range(12)),
    *(B/name for name in ("policy.lock", "support.lock", "questions_support.json", "routes.lock",
                          "routes_verified.lock", "projection.lock")),
    *ROUTES,
)
HELD = (
    A/"endpoint.lock", *(A/f"questions_endpoint_{k:02d}.json" for k in range(4)),
    A/"effects.lock", A/"trajectories.csv", B/"questions_endpoint.json", B/"endpoint.lock",
    B/"transfer.lock", B/"evaluation.lock", B/"by_position.csv",
)


def safe(path):
    need(type(path) is type(HERE) and path.is_relative_to(ROOT) and path.resolve() == path)
    return path


def constrain(inputs, outputs):
    allowed = set(map(safe, inputs))
    targets = set(map(safe, outputs))
    need(not (allowed & targets))

    def guard(event, args):
        if event == "open":
            filename, _, flags = args
            if not isinstance(filename, (str, Path)):
                raise PermissionError("non-path input")
            path = Path(os.path.abspath(filename))
            if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                if path not in targets or not (flags & os.O_EXCL) or not (flags & os.O_CREAT):
                    raise PermissionError("unplanned or non-exclusive write")
            elif path not in allowed | targets:
                raise PermissionError(f"unplanned input {path.name}")
        if event.startswith(("socket.", "subprocess.", "os.exec", "os.spawn", "os.posix_spawn")) or event in (
                "os.system", "os.remove", "os.rename", "os.truncate", "os.link", "os.symlink"):
            raise PermissionError("external action")
    return guard


def pack(item):
    return (json.dumps(item, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def blob(path):
    need(safe(path).is_file() and 0 < path.stat().st_size < 6_000_000)
    return path.read_bytes()


def pin(path):
    return sha256(blob(path)).hexdigest()


def load(path, expected=None):
    if expected is not None:
        need(re.fullmatch("[a-f0-9]{64}", expected) and pin(path) == expected)
    content = blob(path)
    item = json.loads(content)
    need(content == pack(item))
    return item


def store(path, raw, create):
    need(0 < len(raw) < 6_000_000 and safe(path).parent == HERE)
    if create:
        with path.open("xb") as handle:
            need(handle.write(raw) == len(raw))
            handle.flush()
            os.fsync(handle.fileno())
    need(blob(path) == raw)


def keys(files, root=ROOT):
    return {p.relative_to(root).as_posix(): pin(p) for p in files}


def protect(inputs, outputs):
    need(data.np.__version__ == "2.5.5" and __debug__)
    need(not any(path.exists() for path in (
        ROOT/"SIMULATION.txt", A/"SYNTHETIC.txt", B/"SIMULATION.txt", HERE/"SIMULATION.txt")))
    need(not any(p.exists() for p in outputs))
    rule = constrain(inputs, outputs)
    sys.addaudithook(rule)
    if set(inputs).isdisjoint(HELD):
        for p in HELD:
            try:
                rule("open", (p, "r", os.O_RDONLY))
            except PermissionError:
                continue
            raise ValueError("held input accessible")


def source_checks(a_pin, b_pin):
    verified = load(A/"verified.lock", a_pin)
    repeated = load(A/"repeat.lock", verified["previous"])
    actions = load(A/"actions.lock", repeated["previous"])
    observed = load(A/"support.lock", actions["previous"])
    original = load(A/"decisions.lock", observed["previous"])
    need(verified["scalar"] is True and repeated["scalar"] is False)
    need(all(row["plan"] == pin(A/"decisions.lock") for row in (verified, repeated, actions, observed)))
    need(verified["confirm"] == repeated["confirm"] == actions["confirm"])
    need(observed["count"] == verified["confirm"]["count"] == 147 and verified["confirm"]["pool"] == 12)
    need(actions["files"] == keys(A/f"track_{k:02d}.json" for k in range(12)))
    need(observed["files"] == keys(A/f"questions_support_{k:02d}.json" for k in range(4)))
    source = load(A/"writer_archive.lock", original["archive"])
    contract = load(A/"writing.lock", WRITING)
    need(source["contract"] == WRITING and source["receipts"] == contract["slots"] == 156)
    need(source["public"]["docs/rsi/adaptive-audit/drafts.json"] == pin(A/"drafts.json"))
    training = load(A/"teaching.lock", contract["training"])
    need(original["study"] == contract["training"])
    fit = load(A/"questions_fit_00.json", training["files"]["docs/rsi/adaptive-audit/questions_fit_00.json"])
    need(fit["name"] == "fit" and len(fit["rows"]) == 12)
    b_proof = load(B/"routes_verified.lock", b_pin)
    routes = load(B/"routes.lock", b_proof["decision_ledger"])
    policy = load(B/"policy.lock", b_proof["plan"])
    need(b_proof["plan"] == routes["plan"] and b_proof["checks"] == ["scalar", "all_fields", "all_offsets"])
    need(routes["routes"] == b_proof["routes"] == keys(ROUTES, B))
    need(policy["archive"] == original["archive"] and policy["writing"] == WRITING)
    need(b_proof["support"] == policy["support"] == SUPPORT == pin(B/"support.lock"))
    need(b_proof["projection"] == policy["projection"] == PROJECTION == pin(B/"projection.lock"))
    need(load(B/"support.lock")["payload"] == pin(B/"questions_support.json"))
    return fit["rows"]


def shards(stage):
    need(stage in ("support", "endpoint"))
    pieces = load(A/"sealed.json")["commitments"][stage]
    need(sorted(pieces) == [f"questions_{stage}_{k:02d}.json" for k in range(4)])
    values, indices = [], []
    for name in sorted(pieces):
        batch = load(A/name, pieces[name])
        need(batch["name"] == stage and len(batch["ids"]) == len(batch["rows"]))
        indices.extend(batch["ids"])
        values.extend(batch["rows"])
    need(len(values) == len(set(indices)) == 147)
    return values, indices
