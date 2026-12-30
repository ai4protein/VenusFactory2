"""Single new writer cohort, conditional on the original stop and a distinct roster."""

from collections import Counter
import json
import re
import sys

import transfer_study as study
import transfer_log as delivery
import handoff_collect as acquisition
import handoff_assignment as pairing
import handoff_recheck as review
from handoff_population import ROOT, PRIOR
import blind
import stop_receipt
from transport import digest, lines, need, pack, write
import write_rules as writers

FIRST = study.FIRST
PLAN = ROOT / "transfer.lock"
ARCHIVE = ROOT / "transfer_archive.lock"
ORIGINAL = "4ae9c0845300ac89716e424e302bccaeee352bd207302d852bc59e6f7c8a8e89"
CODE = (
    "transfer_log.py",
    "transfer_study.py",
    "transfer_author.py",
    "test_transfer_delivery.py",
    "test_transfer_study.py",
    "TRANSFER.md",
    "PAIRING.md",
    "LOG.md",
    "fifth.txt",
    "SUCCESSOR.md",
)
RESTRICTION = ("stop_receipt.py", "delivery_stop.json", "STOP.md", "writer_archive.lock")


def method():
    stop_receipt.boundary()
    raw = (PRIOR / "delivery_stop.json").read_bytes()
    need(digest(raw) == ORIGINAL)
    report = json.loads(raw)
    need(report["advance"] is False and report["arms"]["all"]["missing"] == 1)
    manifest = (PRIOR / writers.ARCHIVE).read_bytes()
    need(digest(manifest) == report["archive"])
    teaching = writers.identity()
    need(manifest == pack(dict(method=teaching, outputs=writers.signature_local(PRIOR))))
    acquisition_raw = acquisition.LOCK.read_bytes()
    roster = json.loads(acquisition_raw)
    need(acquisition_raw == pack(roster) and roster["method"] == acquisition.sources())
    n = acquisition.layout(roster)
    count = Counter(str(p) for _, p, _ in roster["plan"]["groups"])
    need(count["0"] >= 36 and count["1"] >= 128)
    roster_check = pairing.ready()
    review.public(require=True)
    pin = [
        pairing.BINDING,
        pairing.OUTPUT,
        review.OUTPUT,
        *(ROOT / f for f in review.CODE),
        *(ROOT / k for k in CODE),
        *(PRIOR / k for k in RESTRICTION),
        acquisition.LOCK,
        writers.METHOD,
    ]
    return dict(
        name=FIRST,
        teaching=teaching,
        files=blind.signature(pin),
        journals=count,
        qualified=roster_check["counts"],
        scheduled=n,
        requests=96,
        reserve_for_successor=24,
        deadline=delivery.LIMIT,
        model=delivery.RUNTIME,
        effort=delivery.EFFORT,
    )


def seal():
    raw = PLAN.read_bytes()
    need(not PLAN.is_symlink() and raw == pack(method()))
    return digest(raw)


def virgin(*paths):
    need(not any(p.is_symlink() or p.exists() for p in paths))


def no_late():
    stop_receipt.boundary()
    names = (
        "transfer_observations.json",
        "transfer_actions.lock",
        "transfer_terminal.json",
        "transfer_decision.lock",
        "transfer_results.lock",
    )
    virgin(*(ROOT / k for k in names))


def not_exported(phase):
    no_late()
    virgin(*study.files(phase), ROOT / f"{phase}_archive.lock")


def freeze():
    for phase in delivery.COHORTS:
        not_exported(phase)
        virgin(delivery.directory(phase))
    virgin(PLAN)
    pairing.ready()
    review.guarded()
    need(delivery.directory(FIRST) != writers.RESERVED)
    need(len(writers.prepare()) == 4)
    writers.check_environment()
    write(PLAN, method())
    print("transfer authoring", seal(), flush=True)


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
    eligible(before)
    for value, p in zip(before, study.files(FIRST)[2:-1], strict=True):
        need(pack(value) == p.read_bytes())


def author(phase, key, validate, waves, before=None):
    """Run with a single locked reservation directory and one CLI invocation per slot."""
    need(key == validate())
    prerequisite(phase, key, before)
    review.guarded()
    not_exported(phase)
    folder = delivery.directory(phase)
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
        receipt = study.trace(phase, key, lines(paths[0]), lines(paths[1]))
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
    result = study.verify(FIRST, key, writers.prepare())
    need(spec["advance"] is result[1]["accounting"]["advance"])
    return result


def eligible(result):
    need(result[1]["accounting"]["advance"] is True)
    return result


if __name__ == "__main__":
    argv = sys.argv[1:]
    if argv == ["--freeze"]:
        freeze()
    elif len(argv) == 2 and argv[0] == "--author":
        need(argv[1] == seal())
        author(FIRST, argv[1], seal, writers.prepare())
    elif argv == ["--export"]:
        transfer_files(FIRST, seal(), seal, writers.prepare())
    elif argv == ["--check"]:
        summary(verify_first())
    elif argv == ["--private"]:
        summary(study.verify(FIRST, seal(), writers.prepare(), private=True))
    else:
        raise SystemExit("Use --freeze, --author with the digest, --private, --export or --check")
