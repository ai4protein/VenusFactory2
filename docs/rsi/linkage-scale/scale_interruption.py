"""Reconstruct one interrupted reservation without resuming it or granting a later stage."""

from datetime import datetime, timezone
import json
import math
import sys

import scale_author as author
import scale_cohort as study
from transport import digest, need, pack, write

b = author.b
ledger = study.delivery.ledger
METHOD = "b83d8ca19ead523defad295389572556d94badea1abd151328f4d167661e1d36"
ELIGIBLE = "537f38f2ac44d603bf79abb8fd5f074bb5b7ac6d401cc6a4465b92be96d51e30"
EARLY = "5145e7e98c598c73c0cedb7b0ded6b9f1a7a4eac82d3cd74974dff70cac60ae2"
TIES = "f105cfc94308258384c3e1597a65f2894744169f2b7db43fa799fd085bde169f"
HALT = b.ROOT / "interruption.json"


def early():
    author.not_exported(study.FIRST)
    need(author.seal() == METHOD)
    for path, key in [
        (author.capacity.SCREEN, ELIGIBLE),
        (b.ROOT / "recount.json", EARLY),
        (b.ROOT / "ties.json", TIES),
    ]:
        need(digest(b.plain(path).read_bytes()) == key)
    c = b.load(author.capacity.SCREEN)
    r = b.load(b.ROOT / "recount.json")
    need(c["qualified"] is True and r["capacity_pass"] is True)
    need(pack(c["screen"]) == pack(r["screen"]) and r["origin_sha256"] == c["origin"])
    wave = author.prepare()[0]
    jobs = []
    for block, arm, g in next(study.design.schedule(study.FIRST)):
        need((block, g) == (0, 1))
        name = study.design.case(study.FIRST, block, arm, g)
        report = study.feedback(wave, arm, [])
        jobs.append(
            (name, study.request(arm, [], [report]), study.writers.FIELDS, study.writers.parse)
        )
    need(len(jobs) == 3)
    return jobs


def header(jobs):
    reservation = study.delivery.header(study.FIRST, METHOD)
    start = dict(
        batch=0, previous=digest(pack(reservation)), jobs=list(map(ledger._describe, jobs))
    )
    return reservation, start


def stamp(value):
    t = datetime.fromisoformat(value)
    need(t.tzinfo == timezone.utc)
    return t


def evidence(jobs, rows, events, records):
    need(len(rows) == len(records) == len(jobs) == 3 and len(events) == 6)
    need(len({row["receipt_digest"] for row in rows}) == 3)
    need(len({row["case"] for row in rows}) == 3)
    need("transport_exception" in ledger._FATAL)
    reservation, start = header(jobs)
    timestamps = [stamp(item["utc"]) for item in events]
    need(timestamps == sorted(timestamps))
    empty = dict.fromkeys(study.delivery.COUNTS)
    for i, (job, row, rec) in enumerate(zip(jobs, rows, records, strict=True)):
        case, request, *_ = job
        need(b.f.hexadecimal(row["receipt_digest"]))
        secs = row["seconds"]
        need(
            type(secs) in (float, int)
            and math.isfinite(secs)
            and 0 <= secs <= reservation["timeout"]
        )
        expected = dict(
            case=case,
            rule=None,
            status="failed_delivery",
            issues=["transport_exception"],
            requested=reservation["model"],
            effort=reservation["effort"],
            version=None,
            observed_model=False,
            observed_effort=False,
            deadline=reservation["timeout"],
            seconds=secs,
            reconnections=0,
            usage=empty,
            cost_usd=None,
            total_source="unknown",
            request=digest(request.encode()),
            receipt_digest=row["receipt_digest"],
        )
        need(pack(row) == pack(expected))
        need(
            pack(rec)
            == pack(
                dict(
                    error="transport_exception",
                    exception_type="PermissionError",
                    events=0,
                    started=rec["started"],
                    finished=rec["finished"],
                )
            )
        )
        need(timestamps[2] <= stamp(rec["started"]) <= stamp(rec["finished"]) <= timestamps[i + 3])
        before, after = events[i], events[i + 3]
        need(
            before
            == dict(event="reserved", name=case, prompt_digest=row["request"], utc=before["utc"])
        )
        need(
            after
            == dict(event="failed_delivery", name=case, digest=digest(pack(row)), utc=after["utc"])
        )
    return dict(
        disposition="halted_in_first_batch",
        authorized=False,
        protocol=METHOD,
        development=ELIGIBLE,
        independent=EARLY,
        ties=TIES,
        reservation=reservation,
        start=start,
        planned=96,
        reserved=3,
        unreserved=93,
        complete_batches=0,
        completion_seal=False,
        submitted_rules=0,
        model_confirmations=0,
        effort_confirmations=0,
        usage=empty,
        unmeasured=3,
        scored_targets=0,
        later_disclosures=[],
        rows=rows,
        events=events,
        exceptions=records,
        requests_hash=digest(b"".join(map(pack, rows))),
        attempts_hash=digest(b"".join(map(pack, events))),
    )


def private(jobs):
    folder = study.directory(study.FIRST)
    need(not study.directory(study.NEXT).exists())

    def exact(path, names):
        need(b.plain(path).is_dir())
        need({p.name for p in path.iterdir()} == names)

    exact(folder, {"private", ".batches", "requests.jsonl", "attempts.jsonl"})
    exact(folder / ".batches", {"reservation", "owner", "00.start"})
    exact(folder / "private", {job[0] + ".json" for job in jobs})
    res, first = header(jobs)
    for name, data in (("owner", 1), ("reservation", res), ("00.start", first)):
        need(ledger._read(folder / ".batches" / name) == pack(data))
    rows = ledger._lines(folder / "requests.jsonl", 3)
    events = ledger._lines(folder / "attempts.jsonl", 6)
    meter = author.writers.adapter.runtime()
    facts = []
    for job, row in zip(jobs, rows, strict=True):
        path = folder / "private" / (job[0] + ".json")
        need(pack(study.delivery.project(meter, job, path)) == pack(row))
        raw = json.loads(ledger._read(path))
        need(raw["events"] == [] and raw["raw"] is None and raw["actual_model"] is None)
        need(raw["problems"] == ["transport_exception"] and raw["turn_completed_seconds"] is None)
        need("version" not in raw and "exit" not in raw)
        facts.append(
            dict(
                error=raw["error"],
                exception_type=raw["exception_type"],
                events=len(raw["events"]),
                started=raw["started"],
                finished=raw["finished"],
            )
        )
    return evidence(jobs, rows, events, facts)


def public(jobs):
    data = b.load(HALT)
    need(pack(data) == pack(evidence(jobs, data["rows"], data["events"], data["exceptions"])))
    return data


def blocked():
    """Reproduce only the policy decision, without asking the OS to start a process."""
    try:
        sys.audit("subprocess.Popen", "codex", ["codex", "--version"], None, None)
    except PermissionError as exc:
        need(str(exc) == "offline historical inventory")
    else:
        raise ValueError("missing offline restriction")


if __name__ == "__main__":
    b.prevent_private()
    args = sys.argv[1:]
    need(args in (["--record"], ["--private"], ["--check"]))
    blocked()
    jobs = early()
    if args == ["--record"]:
        author.virgin(HALT)
        write(HALT, private(jobs))
    record = public(jobs)
    if args == ["--private"]:
        need(pack(record) == pack(private(jobs)))
    blocked()
    print(record["disposition"], record["reserved"], record["unmeasured"], digest(pack(record)))
