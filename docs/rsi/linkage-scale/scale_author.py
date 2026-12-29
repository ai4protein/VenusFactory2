"""Run a new local writer cohort only after the linkage capacity and integrity gates."""

import json
import re
import sys

import scale_blind as b
import scale_capacity as capacity
import scale_cohort as study
import scale_review as review
import blind
import experience
import transfer_log as delivery
import write_rules as writers
from transport import digest, lines, need, pack, write

ROOT = b.ROOT
FIRST = study.FIRST
PLAN = ROOT / "transfer.lock"
ARCHIVE = ROOT / "transfer_archive.lock"
CODE = (
    "scale_cohort.py",
    "scale_author.py",
    "scale_teacher.py",
    "test_scale_author.py",
    "instructions.txt",
    "fifth.txt",
    "WRITERS.md",
)
SERVICE = (
    "transfer_log.py",
    "transfer_study.py",
    "test_transfer_study.py",
    "test_transfer_delivery.py",
    "LOG.md",
    "TRANSFER.md",
    "SUCCESSOR.md",
)
CLOSED = (
    "support.json",
    "extra.json",
    "test.json",
    "unused.json",
    "evaluation.lock",
    "actions.lock",
    "actions.json",
    "outcomes.json",
    "terminal.lock",
)


def screened(result):
    """Only the prespecified first four assessments may qualify the study."""
    need(result["qualified"] is True)
    need(104 <= result["target_n"] <= 296)
    need(set(result["screen"]) == {"decision", "approval"})
    for entry in result["screen"].values():
        need(entry["available"] is True and entry["paired_n"] == 320)
    return result


def method():
    manifest = b.load(b.SUMMARY)
    need(b.seal() == manifest["plan"])
    review.receipt(manifest)
    screen = screened(b.load(capacity.SCREEN))
    need(screen["design"] == digest(pack(manifest)))
    need(screen["disclosed"] == digest(b.plain(capacity.ANSWER).read_bytes()))
    need(manifest["size"] - 524 == screen["target_n"])
    checks = [
        b.LOCK,
        b.SUMMARY,
        review.REPORT,
        capacity.ANSWER,
        capacity.SCREEN,
        *(ROOT / k for k in CODE),
        *(b.a.h.LINKS / k for k in SERVICE),
        *(writers.HERE / f for f in writers.PROCEDURE),
        *(writers.ROOT / f for f in writers.EFFECTIVE),
        writers.HERE / "blind.py",
    ]
    need(
        all(
            b.plain(ROOT / k).is_file() and digest((ROOT / k).read_bytes()) == v
            for k, v in manifest["files"].items()
        )
    )
    need(set(ROOT.glob("design_*.jsonl")) == {ROOT / k for k in manifest["files"]})
    return dict(
        name="linkage-scale",
        files=blind.signature(checks),
        assessment=320,
        reserved=screen["target_n"],
        requests=96,
        reserve_for_successor=24,
        deadline=delivery.LIMIT,
        model=delivery.RUNTIME,
        effort=delivery.EFFORT,
    )


def prepare():
    """Recompute the root and its eligibility from the allowed positions only."""
    material = b.public()
    review.receipt(material[0])
    item = b.load(capacity.ANSWER)
    result = screened(capacity.assess(material, item))
    need(pack(result) == b.plain(capacity.SCREEN).read_bytes())
    groups, table, beta = capacity.training(material, item)
    need(digest(pack(table)) == result["origin"] and pack(beta) == pack(result["coefficients"]))
    need(len(groups["waves"]) == 4 and all(len(w["assess"]) == 80 for w in groups["waves"]))
    return experience.context(table, groups)


def guard():
    """A fresh calculation precedes any reservation and secret opening."""
    return screened(capacity.check(True))


def seal():
    raw = PLAN.read_bytes()
    need(not PLAN.is_symlink() and raw == pack(method()))
    return digest(raw)


def virgin(*paths):
    need(not any(p.is_symlink() or p.exists() for p in paths))


def no_late():
    virgin(*(ROOT / k for k in CLOSED))


def not_exported(phase):
    no_late()
    if phase == FIRST:
        virgin(
            ROOT / "teacher.json",
            ROOT / "successor.lock",
            study.directory(study.NEXT),
            *study.files(study.NEXT),
            ROOT / "successor_archive.lock",
        )
    virgin(*study.files(phase), ROOT / f"{phase}_archive.lock")


def freeze():
    for phase in delivery.COHORTS:
        not_exported(phase)
        virgin(study.directory(phase))
    virgin(PLAN)
    guard()
    need(study.directory(FIRST) != writers.RESERVED)
    need(len(prepare()) == 4)
    writers.check_environment()
    write(PLAN, method())
    print("linkage authoring", seal(), flush=True)


def prerequisite(phase, key, before):
    if phase == FIRST:
        need(before is None)
        return
    need(phase == study.NEXT and before is not None)
    grant = ROOT / "successor.lock"
    need(grant.is_file() and not grant.is_symlink())
    raw = grant.read_bytes()
    terms = json.loads(raw)
    need(pack(terms) == raw and digest(raw) == key)
    need(read_archive(FIRST, seal())["advance"] is True)
    need(terms["source_archive"] == digest(ARCHIVE.read_bytes()))
    need(terms["source_method"] == seal())
    eligible(before)
    for value, p in zip(before, study.files(FIRST)[2:-1], strict=True):
        need(pack(value) == p.read_bytes())


def author(phase, key, validate, waves, before=None):
    """Run with a single locked reservation directory and one CLI invocation per slot."""
    need(key == validate())
    prerequisite(phase, key, before)
    guard()
    not_exported(phase)
    folder = study.directory(phase)
    need(folder != writers.RESERVED and folder.resolve() == folder.absolute())
    meter = writers.check_environment()
    with delivery.Reservation(folder, key, phase) as active, delivery.explicit_totals(meter):

        def invoke(jobs):
            not_exported(phase)
            need(key == validate())
            return active.send(meter, jobs)

        result = study.generate(phase, waves, invoke, before)
        need(key == validate())
        paths = study.files(phase, private=True)
        for path, obj in zip(paths[2:-1], result, strict=True):
            blind.retain(path, obj)
        receipt = study.design.trace(phase, key, lines(paths[0]), lines(paths[1]))
        need(receipt["metered"] is result[1]["accounting"]["metered"])
        blind.retain(paths[-1], receipt)
        need(pack(active.finish()) == pack(receipt))
        print(
            "recorded", receipt["last"], "advance", result[1]["accounting"]["advance"], flush=True
        )


def summary(result):
    x = result[1]["accounting"]
    print("eligible", x["advance"], "support", x["support"], "metered", x["metered"])
    for k, s in x["account"].items():
        print(
            k,
            s["by_wave"],
            "reported subset",
            s["measured_only"]["total_tokens"],
            "missing",
            s["missing"]["total_tokens"],
            "confirmed",
            s["model_confirmations"],
            s["effort_confirmations"],
            "events",
            dict(s["issues"]),
        )


def transfer_files(phase, key, validate, waves, before=None):
    """Copy only typed projections, including failures, then independently replay them."""
    no_late()
    virgin(ROOT / f"{phase}_archive.lock")
    need(key == validate())
    prerequisite(phase, key, before)
    result = study.verify(phase, key, waves, before, private=True)
    source = study.files(phase, private=True)
    dest = study.files(phase)
    blobs = []
    for original in source:
        blob = original.read_bytes()
        need(0 < len(blob) < 6_000_000 and b"\r" not in blob)
        need(
            not re.search(
                rb'"(?:raw|id|username|answer|prompt|title|article|journal|doi|pmid|abstract)"\s*:\s*"',
                blob,
            )
        )
        need(
            not re.search(
                rb"(?:sk-[a-zA-Z0-9_-]{25,}|olp_[a-zA-Z0-9]{18,}|ghp_[0-9a-zA-Z]{20,}|Bearer [A-Za-z0-9_-]{25,})",
                blob,
            )
        )
        blobs.append(blob)
    need(key == validate())
    no_late()
    virgin(ROOT / f"{phase}_archive.lock")
    for path, data in zip(dest, blobs, strict=True):
        need(not path.is_symlink() and (not path.exists() or path.read_bytes() == data))
    for path, data in zip(dest, blobs, strict=True):
        if not path.exists():
            with path.open("xb") as stream:
                stream.write(data)
        need(path.read_bytes() == data)
    replay = study.verify(phase, key, waves, before)
    need(pack(replay) == pack(result))
    data = dict(
        method=key, outputs=blind.signature(dest), advance=result[1]["accounting"]["advance"]
    )
    write(ROOT / f"{phase}_archive.lock", data)
    summary(replay)


def read_archive(phase, key):
    path = ROOT / f"{phase}_archive.lock"
    raw = path.read_bytes()
    data = json.loads(raw)
    need(not path.is_symlink() and pack(data) == raw and type(data["advance"]) is bool)
    need(
        data
        == dict(method=key, outputs=blind.signature(study.files(phase)), advance=data["advance"])
    )
    return data


def verify_first():
    key = seal()
    spec = read_archive(FIRST, key)
    result = study.verify(FIRST, key, prepare())
    need(spec["advance"] is result[1]["accounting"]["advance"])
    return result


def eligible(result):
    obj = result[1]["accounting"]
    need(obj["advance"] is True and obj["turn_integrity"] is True and obj["ambiguous_slots"] == [])
    need(obj["support"] is True and obj["metered"] is True)
    return result


if __name__ == "__main__":
    b.prevent_private()
    argv = sys.argv[1:]
    if argv == ["--freeze"]:
        freeze()
    elif len(argv) == 2 and argv[0] == "--author":
        need(argv[1] == seal())
        author(FIRST, argv[1], seal, prepare())
    elif argv == ["--export"]:
        transfer_files(FIRST, seal(), seal, prepare())
    elif argv == ["--check"]:
        summary(verify_first())
    elif argv == ["--private"]:
        summary(study.verify(FIRST, seal(), prepare(), private=True))
    else:
        raise SystemExit("Use --freeze, --author with the digest, --private, --export or --check")
