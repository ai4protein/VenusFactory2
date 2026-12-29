"""Order, history isolation, prequential reports and whole-cohort public replay."""

from collections import Counter
from datetime import datetime

import transfer_log as delivery
from handoff_population import ROOT
from transport import digest, lines, need, pack
from experience import ARMS, LEVERS, coded, feedback
from succession import drafts
import write_rules as writers

FIRST = "transfer"
NEXT = "successor"
SUMMARY = (
    "requests.jsonl",
    "attempts.jsonl",
    "reports.json",
    "drafts.json",
    "errors.json",
    "ledger.lock",
)
FIFTH = ROOT / "fifth.txt"


def files(phase, private=False):
    need(phase in delivery.COHORTS)
    if private:
        return [delivery.directory(phase) / k for k in SUMMARY]
    return [ROOT / f"{phase}_{k}" for k in SUMMARY]


def schedule(phase):
    need(phase in delivery.COHORTS)
    for g in range(1, 5) if phase == FIRST else (5,):
        for b in range(writers.N):
            yield [(b, ARMS[(b + g - 1 + q) % len(ARMS)], g) for q in range(len(ARMS))]


def case(phase, b, arm, g):
    return f"{phase}-{b}-{arm}-{g}"


def gate(phase, rows):
    """Count failures as spent calls. The complete-cohort total is null if any count is missing."""
    expected = [case(phase, *slot) for batch in schedule(phase) for slot in batch]
    need([r["case"] for r in rows] == expected)
    need(len(rows) == len({r["receipt_digest"] for r in rows}) == 3 * delivery.COHORTS[phase])
    for row in rows:
        delivery.validate(row, phase)
    metered = all(map(delivery.complete, rows))
    support = True
    details = {}
    for arm in (*ARMS, "all"):
        seq = [r for r in rows if arm == "all" or f"-{arm}-" in r["case"]]
        good = [r for r in seq if r["status"] == "valid"]
        valid = [
            sum(r["case"].endswith(f"-{i}") for r in good)
            for i in (range(1, 5) if phase == FIRST else (5,))
        ]
        if arm != "all":
            support &= (
                (min(valid) >= 4 and sum(valid) >= 24) if phase == FIRST else (sum(valid) >= 6)
            )
        counts, missing, partial = {}, {}, {}
        for k in delivery.COUNTS:
            values = [r["usage"][k] for r in seq]
            partial[k] = sum(v for v in values if v is not None)
            missing[k] = values.count(None)
            counts[k] = None if missing[k] else partial[k]
        details[arm] = dict(
            attempted=len(seq),
            valid=len(good),
            by_wave=valid,
            failures=len(seq) - len(good),
            status=Counter(r["status"] for r in seq),
            versions=Counter(r["version"] for r in seq),
            issues=Counter(issue for r in seq for issue in r["issues"]),
            sources=Counter(r["total_source"] for r in seq),
            totals=counts,
            measured_only=partial,
            missing=missing,
            reconnects=sum(r["reconnections"] for r in seq),
            microseconds=sum(round(1_000_000 * r["seconds"]) for r in seq),
            missing_cost=sum(r["cost_usd"] is None for r in seq),
            model_confirmations=sum(r["observed_model"] for r in seq),
            effort_confirmations=sum(r["observed_effort"] for r in seq),
        )
    result = dict(
        advance=bool(metered and support), support=bool(support), metered=metered, account=details
    )
    if phase == FIRST:
        need(writers.accounting(rows)["advance"] is result["advance"])
    return result


def fifth_prompt(arm, history, reports):
    need(arm in ARMS and len(history) == 4 and len(reports) == 5)
    current = drafts([writers.program(o) for o in history])[-1]
    state = dict(
        available=int(arm != "absent"),
        generation=5,
        draft=current.export(),
        offers=history,
        reports=[coded(r) for r in reports],
    )
    return FIFTH.read_text("ascii") + pack(state).decode("ascii")


def previous(phase, before):
    keys = [(i, a) for i in range(writers.N) for a in ARMS]
    prior = {k: [] for k in keys}
    reports = {k: [] for k in keys}
    if phase == NEXT:
        need(before is not None and before[1]["accounting"]["advance"] is True)
        for j, (x, rec) in enumerate(zip(before[0], before[1]["logs"], strict=True)):
            key = rec["block"], rec["arm"]
            need(key in prior and len(prior[key]) == rec["generation"] - 1 == j // 24)
            need(rec["case"] == x["case"] == case(FIRST, *key, rec["generation"]))
            prior[key].append(rec["proposal"])
            reports[key].append(x["summary"])
        need(all(len(v) == 4 for v in prior.values()))
    else:
        need(before is None and phase == FIRST)
    return prior, reports


def generate(phase, waves, send, before=None):
    prior, reports = previous(phase, before)
    need(len(waves) == (4 if phase == FIRST else 1))
    history, accepted, records, exceptions = [], [], [], []
    for slots in schedule(phase):
        jobs = []
        for b, a, g in slots:
            key = (b, a)
            seq = prior[key]
            need(len(seq) == len(reports[key]) == g - 1)
            report = feedback(
                waves[g - 1 if phase == FIRST else 0], a, [writers.program(v) for v in seq]
            )
            reports[key].append(report)
            make = writers.request if phase == FIRST else fifth_prompt
            text = make(a, seq, reports[key])
            name = case(phase, b, a, g)
            jobs.append((name, text, writers.FIELDS, writers.parse))
            history.append(dict(case=name, request=digest(text.encode()), summary=report))
        for slot, job, row in zip(slots, jobs, send(jobs), strict=True):
            b, a, g = slot
            need(row["case"] == job[0] and row["request"] == digest(job[1].encode()))
            offer = delivery.validate(row, phase)
            seq = prior[(b, a)]
            old = drafts([writers.program(v) for v in seq])[-1]
            new = offer or old
            changed = [k for k in LEVERS if old.export()[k] != new.export()[k]]
            seq.append(row["rule"])
            records.append(row)
            accepted.append(
                dict(
                    block=b,
                    arm=a,
                    generation=g,
                    case=row["case"],
                    status=row["status"],
                    draft=new.export(),
                    changed=changed,
                    proposal=row["rule"],
                )
            )
            if row["status"] != "valid":
                exceptions.append(
                    {k: row[k] for k in ("case", "receipt_digest", "usage", "issues", "status")}
                )
    return history, dict(logs=accepted, accounting=gate(phase, records)), exceptions


def trace(phase, method, records, events):
    """Derive the private session's hash chain from projections alone."""
    n = delivery.COHORTS[phase]
    need(len(records) == 3 * n and len(events) == 6 * n)
    previous = digest(pack(delivery.header(phase, method)))
    fields = digest(pack(writers.FIELDS))
    for i in range(n):
        rows = records[3 * i : 3 * i + 3]
        block = events[6 * i : 6 * i + 6]
        jobs = []
        for a, z, row in zip(block[:3], block[3:], rows, strict=True):
            name, ident = row["case"], row["request"]
            jobs.append(dict(case=name, request=ident, fields=fields))
            need(a == dict(event="reserved", name=name, prompt_digest=ident, utc=a["utc"]))
            need(z == dict(event=row["status"], name=name, digest=digest(pack(row)), utc=z["utc"]))
            need(datetime.fromisoformat(a["utc"]) <= datetime.fromisoformat(z["utc"]))
        start = digest(pack(dict(batch=i, previous=previous, jobs=jobs)))
        seal = dict(start=start, requests=digest(pack(rows)), attempts=digest(pack(block)))
        previous = digest(pack(seal))
    return dict(
        last=previous,
        method=method,
        metered=all(map(delivery.complete, records)),
        phase=phase,
        batches=n,
    )


def verify(phase, method, waves, before=None, private=False):
    paths = files(phase, private)
    need(all(p.is_file() and not p.is_symlink() and p.resolve() == p.absolute() for p in paths))
    records, events = [lines(p) for p in paths[:2]]
    image = trace(phase, method, records, events)
    need(pack(image) == paths[-1].read_bytes())
    tracker = iter(records)
    meter = writers.adapter.runtime() if private else None

    def replay(jobs):
        rows = [next(tracker) for _ in jobs]
        if private:
            for job, row in zip(jobs, rows, strict=True):
                target = delivery.directory(phase) / "private" / (job[0] + ".json")
                need(pack(delivery.project(meter, job, target)) == pack(row))
        return rows

    result = generate(phase, waves, replay, before)
    need(next(tracker, None) is None)
    need(image["metered"] is result[1]["accounting"]["metered"])
    if private:
        root = delivery.directory(phase)
        need((root / ".batches" / "complete").read_bytes() == pack(image))
        need(
            {p.name for p in (root / "private").iterdir()} == {r["case"] + ".json" for r in records}
        )
    for document, path in zip(result, paths[2:-1], strict=True):
        need(pack(document) == path.read_bytes())
    return result
