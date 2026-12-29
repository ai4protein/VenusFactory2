"""Build each writer history from a checked, anonymous teaching packet."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
METHODS = ROOT.parent / "citation-feedback"
HANDOFF = ROOT.parent / "citation-handoff"
for folder in [METHODS, HANDOFF]:
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
from transport import digest, lines, need, pack  # noqa: E402
from experience import ARMS, LEVERS, coded, feedback  # noqa: E402
from succession import drafts  # noqa: E402
import transfer_log as delivery  # noqa: E402
import transfer_study as design  # noqa: E402
import write_rules as writers  # noqa: E402


FIRST = design.FIRST
NEXT = design.NEXT
SUMMARY = design.SUMMARY
TEMPLATES = ROOT.parent / "linkage-scale"
FIFTH = TEMPLATES / "fifth.txt"
PROMPT = TEMPLATES / "instructions.txt"


def directory(phase):
    need(phase in delivery.COHORTS)
    # The phase names and receipt formats are unchanged, but the stores never overlap.
    path = ROOT.parents[3] / ("journal-transfer-" + phase + "-receipts")
    need(path != delivery.directory(phase) and path != writers.RESERVED)
    need(not path.is_symlink() and path.resolve() == path.absolute())
    return path


def request(arm, history, reports):
    """Use only the current history's latest draft and its own feedback."""
    generation = len(reports)
    need(arm in ARMS and len(history) + 1 == generation and 1 <= generation <= 5)
    current = drafts([writers.program(o) for o in history])[-1]
    state = dict(
        available=int(arm != "absent"),
        generation=generation,
        draft=current.export(),
        offers=history,
        reports=[coded(r) for r in reports],
    )
    template = FIFTH if generation == 5 else PROMPT
    return template.read_text("ascii") + pack(state).decode("ascii")


# Transport failures consume their slot. Other issues may compromise the
# one-turn boundary even when the reconciled token counters agree.
DELIVERY_FAILURES = frozenset(
    {
        "timeout",
        "missing_completion",
        "turn_failed",
        "cli_failed",
        "invalid_response",
        "oversize_response",
    }
)


def gate(phase, records):
    accounting = design.gate(phase, records)
    ambiguous = [row["case"] for row in records if set(row["issues"]) - DELIVERY_FAILURES]
    accounting["ambiguous_slots"] = ambiguous
    accounting["turn_integrity"] = not ambiguous
    accounting["advance"] = accounting["advance"] and not ambiguous
    return accounting


def files(phase, private=False):
    need(phase in delivery.COHORTS)
    if private:
        return [directory(phase) / k for k in SUMMARY]
    return [ROOT / f"{phase}_{k}" for k in SUMMARY]


def generate(phase, waves, send, before=None):
    prior, reports = design.previous(phase, before)
    need(len(waves) == (4 if phase == FIRST else 1))
    history, accepted, records, exceptions = [], [], [], []
    for slots in design.schedule(phase):
        jobs = []
        for b, a, g in slots:
            key = (b, a)
            seq = prior[key]
            need(len(seq) == len(reports[key]) == g - 1)
            report = feedback(
                waves[g - 1 if phase == FIRST else 0], a, [writers.program(v) for v in seq]
            )
            reports[key].append(report)
            text = request(a, seq, reports[key])
            name = design.case(phase, b, a, g)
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


def verify(phase, method, waves, before=None, private=False):
    paths = files(phase, private)
    need(all(p.is_file() and not p.is_symlink() and p.resolve() == p.absolute() for p in paths))
    records, events = [lines(p) for p in paths[:2]]
    image = design.trace(phase, method, records, events)
    need(pack(image) == paths[-1].read_bytes())
    tracker = iter(records)
    meter = writers.adapter.runtime() if private else None

    def replay(jobs):
        rows = [next(tracker) for _ in jobs]
        if private:
            for job, row in zip(jobs, rows, strict=True):
                target = directory(phase) / "private" / (job[0] + ".json")
                need(pack(delivery.project(meter, job, target)) == pack(row))
        return rows

    result = generate(phase, waves, replay, before)
    need(next(tracker, None) is None)
    need(image["metered"] is result[1]["accounting"]["metered"])
    if private:
        root = directory(phase)
        need((root / ".batches" / "complete").read_bytes() == pack(image))
        need(
            {p.name for p in (root / "private").iterdir()} == {r["case"] + ".json" for r in records}
        )
    for document, path in zip(result, paths[2:-1], strict=True):
        need(pack(document) == path.read_bytes())
    return result
