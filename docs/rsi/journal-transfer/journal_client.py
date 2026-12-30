"""One locked client for a single anonymous packet. This module has no opening code."""

import re
import sys

import journal_launch as launch
import journal_packet as bridge
from journal_packet import FIRST, NEXT, ROOT, study
import blind
from transport import digest, lines, need, pack, write

ledger = study.delivery
MISSING = (
    "support.json",
    "extra.json",
    "test.json",
    "unused.json",
    "actions.json",
    "actions.lock",
    "evaluation.lock",
    "outcomes.json",
    "terminal.lock",
)


def before_publication(phase):
    missing = [ROOT / n for n in MISSING]
    missing.extend(study.files(phase))
    missing.extend(
        (ROOT / (phase + "_archive.lock"), study.directory(phase) / ".batches" / "complete")
    )
    if phase == FIRST:
        missing.extend(
            (
                ROOT / "teacher.json",
                ROOT / "successor.lock",
                bridge.packet(NEXT),
                study.directory(NEXT),
            )
        )
    need(not any(p.exists() or p.is_symlink() for p in missing))


def first_batch(phase, waves, previous):
    prior, reports = study.design.previous(phase, previous)
    result = []
    for i, arm, g in next(study.design.schedule(phase)):
        seq = prior[i, arm]
        summary = study.feedback(waves[0], arm, [study.writers.program(s) for s in seq])
        prompt = study.request(arm, seq, [*reports[i, arm], summary])
        result.append(
            dict(case=study.design.case(phase, i, arm, g), request=digest(prompt.encode()))
        )
    return result


def ticket(phase, probe, data, first):
    need(phase in (FIRST, NEXT))
    return dict(
        phase=phase,
        client=digest(pack(probe)),
        packet=digest(pack(data)),
        checks=first,
        model=ledger.RUNTIME,
        effort=ledger.EFFORT,
        timeout=ledger.LIMIT,
        batches=ledger.COHORTS[phase],
        batch_size=3,
        authorized=True,
    )


def authenticate(phase, key, probe):
    need(phase in (FIRST, NEXT) and re.fullmatch("[a-f0-9]{64}", key))
    before_publication(phase)
    method = launch.public(ROOT / (phase + ".lock"))
    need(digest(pack(method)) == key)
    data = launch.public(bridge.packet(phase))
    permitted = method["dispatch"]
    need(pack(permitted) == pack(ticket(phase, probe, data, permitted["checks"])))
    need(launch.public(launch.LAUNCH) == probe)
    for relative, expected in probe["client"].items():
        path = launch.file(launch.REPO / relative)
        need(path.is_relative_to(launch.REPO) and digest(path.read_bytes()) == expected)
    return data, permitted


def verify(phase, key, probe):
    data, permitted = authenticate(phase, key, probe)
    waves, before = bridge.prepare(phase, data)
    direct = first_batch(phase, waves, before)
    need(direct == permitted["checks"])
    print("checked", phase, len(waves), len(direct), digest(pack(direct)), flush=True)
    return waves, before


def run(phase, key, probe, meter, guard):
    waves, before = verify(phase, key, probe)
    folder = study.directory(phase)
    need(folder == guard.folder and not guard.can_send and guard.turns == 0)
    with ledger.Reservation(folder, key, phase) as active, ledger.explicit_totals(meter):

        def invoke(jobs):
            authenticate(phase, key, probe)
            need(
                len(jobs) == 3
                and all(j[2] == launch.FIELDS and j[3] is study.writers.parse for j in jobs)
            )
            guard.can_send = True
            try:
                rows = active.send(meter, jobs)
            finally:
                guard.can_send = False
            need(all(r["version"] == probe["cli"] for r in rows))
            return rows

        result = study.generate(phase, waves, invoke, before)
        authenticate(phase, key, probe)
        paths = study.files(phase, private=True)
        for path, obj in zip(paths[2:-1], result, strict=True):
            blind.retain(path, obj)
        receipt = study.design.trace(phase, key, lines(paths[0]), lines(paths[1]))
        need(receipt["metered"] is result[1]["accounting"]["metered"])
        blind.retain(paths[-1], receipt)
        need(pack(active.finish()) == pack(receipt))
        print(
            "terminal",
            receipt["last"],
            "eligible",
            result[1]["accounting"]["advance"],
            "new client turns",
            guard.turns,
            flush=True,
        )


def main(args):
    if args == ["--probe"]:
        phase = None
        need(not launch.LAUNCH.exists() and not launch.LAUNCH.is_symlink())
    else:
        need(len(args) == 3 and args[0] in ("--ready", "--author") and args[1] in (FIRST, NEXT))
        phase = args[1]
    meter = study.writers.check_environment()
    guard = launch.Boundary(meter, phase)
    sys.addaudithook(guard)
    probe = launch.probe(meter, guard)
    if phase is None:
        write(launch.LAUNCH, probe)
        print(
            "version only", probe["cli"], probe["probes"], "turns", guard.turns, digest(pack(probe))
        )
    elif args[0] == "--ready":
        verify(phase, args[2], probe)
        need(guard.turns == 0 and not guard.can_send)
        print("no requests")
    else:
        run(phase, args[2], probe, meter, guard)


if __name__ == "__main__":
    main(sys.argv[1:])
