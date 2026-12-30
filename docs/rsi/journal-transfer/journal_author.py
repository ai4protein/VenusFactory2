"""Authorize a separate writer and verify full histories offline. Never start a subprocess."""

import json
import re
import sys

import journal_blind as b
import journal_packet as packets
import journal_client as client
import journal_launch as launch
import journal_capacity as capacity
import journal_cohort as study
import journal_review as review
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
    "journal_cohort.py",
    "journal_author.py",
    "journal_teacher.py",
    "journal_packet.py",
    "journal_launch.py",
    "journal_client.py",
    "test_journal_client.py",
    "test_journal_author.py",
    "WRITERS.md",
    "journal_recount.py",
    "recount.json",
    "ties.json",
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
    need(result["target_n"] == 137)
    need(set(result["screen"]) == {"decision", "approval"})
    for entry in result["screen"].values():
        need(entry["available"] is True and entry["paired_n"] == 320)
    return result


def check_recount(screen):
    earlier = b.load(ROOT / "recount.json")
    ties = b.load(ROOT / "ties.json")
    need(earlier["capacity_pass"] is True and earlier["early_openings_verified"] == 6464)
    for k in (
        "fitted_coefficients_match",
        "all_per_wave_counts_and_paired_differences_match",
        "pooled_statistics_match",
    ):
        need(earlier[k] is True)
    need(screen["origin"] == earlier["origin_sha256"] == ties["early_rank_digest"])
    need(pack(screen["screen"]) == pack(earlier["screen"]))
    need(earlier["public_input_sha256"]["capacity.json"] == digest(pack(screen)))
    need(earlier["public_input_sha256"]["early.json"] == screen["disclosed"])
    need(
        ties["overall"]["slots"]["eligible"]
        == screen["screen"]["approval"]["decisions"]["restore_eligible"]
    )


def proof():
    record = b.load(launch.LAUNCH)
    need(record["turns"] == 0 and record["probes"] == 3)
    need(record["requested"] == delivery.RUNTIME and record["effort"] == delivery.EFFORT)
    need(record["exec_arguments"] == list(launch.TURN))
    need(re.fullmatch("codex-cli [a-zA-Z0-9_.+-]{1,64}", record["cli"]))
    need(b.f.hexadecimal(record["binary_sha256"]))
    for relative, sig in record["client"].items():
        path = b.plain(launch.REPO / relative)
        need(path.is_relative_to(launch.REPO) and digest(path.read_bytes()) == sig)
    need(
        all(
            (ROOT / n).relative_to(launch.REPO).as_posix() in record["client"]
            for n in launch.REQUIRED
        )
    )
    return record


def authorization(phase):
    data = b.load(packets.packet(phase))
    rows, groups, prior = packets.unpack(phase, data)
    head = groups["waves"][0]
    waves = experience.context(rows, dict(waves=[head]))
    return client.ticket(phase, proof(), data, client.first_batch(phase, waves, prior))


def deposit(phase, table, expected_waves, before=None):
    """The client receives only a rank table, never feature panels or source identities."""
    path = packets.packet(phase)
    virgin(path)
    data = packets.encode(phase, table, before)
    rows, groups, prior = packets.unpack(phase, data)
    need(groups["waves"] == expected_waves)
    need(pack(rows) == pack({j: table[j] for j in packets.window(phase)}))
    original = experience.context(table, dict(waves=expected_waves))
    alternative = experience.context(rows, groups)
    need(
        client.first_batch(phase, original, before) == client.first_batch(phase, alternative, prior)
    )
    write(path, data)
    need(pack(b.load(path)) == pack(data))


def method():
    manifest = b.load(b.SUMMARY)
    need(b.seal() == manifest["plan"])
    review.receipt(manifest)
    screen = screened(b.load(capacity.SCREEN))
    check_recount(screen)
    need(screen["design"] == digest(pack(manifest)))
    need(screen["disclosed"] == digest(b.plain(capacity.ANSWER).read_bytes()))
    need(manifest["size"] - 524 == screen["target_n"])
    checks = [
        b.LOCK,
        b.SUMMARY,
        review.REPORT,
        capacity.ANSWER,
        capacity.SCREEN,
        launch.LAUNCH,
        packets.packet(FIRST),
        study.FIFTH,
        study.PROMPT,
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
        name="journal-transfer",
        dispatch=authorization(FIRST),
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
    virgin(PLAN, packets.packet(FIRST), packets.packet(study.NEXT))
    proof()
    check_recount(guard())
    need(study.directory(FIRST) != writers.RESERVED)
    need(len(prepare()) == 4)
    groups, table, _ = capacity.training(b.public(), b.load(capacity.ANSWER))
    deposit(FIRST, table, groups["waves"])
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
    rows = lines(study.files(phase, True)[0])
    expected = proof()["cli"]
    need(all(r["version"] == expected for r in rows))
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
    need(all(r["version"] == proof()["cli"] for r in lines(study.files(FIRST)[0])))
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
    elif argv == ["--packet"]:
        guard()
        record = b.load(packets.packet(FIRST))
        groups, table, _ = capacity.training(b.public(), b.load(capacity.ANSWER))
        need(pack(record) == pack(packets.encode(FIRST, table)))
        print("verified first packet", seal())
    elif argv == ["--export"]:
        transfer_files(FIRST, seal(), seal, prepare())
    elif argv == ["--check"]:
        summary(verify_first())
    elif argv == ["--private"]:
        summary(study.verify(FIRST, seal(), prepare(), private=True))
    else:
        raise SystemExit("Use --freeze, --packet, --private, --export or --check")
