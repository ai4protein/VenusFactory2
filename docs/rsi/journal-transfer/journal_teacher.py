"""Open the fifth teaching wave only after verifying all four prior waves."""

import sys

import journal_author as first
import journal_blind as b
import journal_capacity as capacity
import journal_cohort as study
import experience
import retrieval
from transport import digest, need, pack, write

NEXT = study.NEXT
GRANT = b.ROOT / "successor.lock"
TEACHER = b.ROOT / "teacher.json"


def authorized():
    plan = first.seal()
    need(first.read_archive(study.FIRST, plan)["advance"] is True)
    return plan


def positions(material, opening):
    """Require 16 learning and 80 assessment components, all disjoint from the first four waves."""
    groups = b.a.role.group_sizes(b.load(b.LOCK)["counts"])
    wave = groups["fifth"]
    expected = [j for batch in wave["learn"] for j in batch] + wave["assess"]
    need(expected == list(range(404, 500)))
    need([len(batch) for batch in wave["learn"]] == [4] * 4 and len(wave["assess"]) == 80)
    panels, keys = capacity.inputs("teacher", opening, material)
    need(set(panels) == set(keys) == set(expected))
    return wave, panels, keys


def terms(opening):
    plan = authorized()
    meta = b.load(b.SUMMARY)
    need(meta["openings"]["teacher"] == 1536)
    return dict(
        dispatch=first.authorization(NEXT),
        source_archive=digest(b.plain(first.ARCHIVE).read_bytes()),
        source_method=plan,
        phase=NEXT,
        panel=meta["plan"],
        teacher=digest(pack(opening)),
        queries=1536,
        slots=24,
        batches=8,
        deadline=study.delivery.LIMIT,
        model=study.delivery.RUNTIME,
        effort=study.delivery.EFFORT,
    )


def permit():
    need(b.plain(GRANT).read_bytes() == pack(terms(b.load(TEACHER))))
    return digest(GRANT.read_bytes())


def disclose(key):
    first.no_late()
    first.not_exported(NEXT)
    first.virgin(GRANT, TEACHER, study.directory(NEXT), first.packets.packet(NEXT))
    need(key == digest(b.plain(first.ARCHIVE).read_bytes()))
    authorized()
    before = first.eligible(first.verify_first())
    root = first.guard()
    data = b.public()
    item = b.load(b.labels("teacher"))
    wave, panels, keys = positions(data, item)
    table = retrieval.outcomes(panels, keys, root["coefficients"])["mrr"]
    first.deposit(NEXT, table, [wave], before)
    record = terms(item)
    need(key == record["source_archive"])
    write(TEACHER, item)
    write(GRANT, record)
    print("fifth teaching wave", permit())


def prepare():
    key = permit()
    before = first.eligible(first.verify_first())
    root = first.guard()
    wave, panels, keys = positions(b.public(), b.load(TEACHER))
    # Keep exactly the same retrieval coefficients as in the first four waves.
    table = retrieval.outcomes(panels, keys, root["coefficients"])["mrr"]
    need(len(table) == 96 and key == permit())
    need(
        b.plain(first.packets.packet(NEXT)).read_bytes()
        == pack(first.packets.encode(NEXT, table, before))
    )
    return key, experience.context(table, {"waves": [wave]}), before


def verified():
    key, waves, before = prepare()
    manifest = first.read_archive(NEXT, key)
    result = study.verify(NEXT, key, waves, before)
    need(manifest["advance"] is result[1]["accounting"]["advance"])
    expected = first.proof()["cli"]
    need(all(r["version"] == expected for r in first.lines(study.files(NEXT)[0])))
    return result


def decision_scope():
    """Read both archives. Authenticating a negative disposition is not a grant."""
    first.eligible(first.verify_first())
    fifth = verified()
    info = fifth[1]["accounting"]
    need(info["turn_integrity"] is True and info["ambiguous_slots"] == [])
    if info["advance"]:
        first.eligible(fifth)
        return 5
    need(info["advance"] is False and (not info["metered"] or not info["support"]))
    return 4


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "--disclose":
        b.prevent_private([b.labels("teacher")])
        disclose(args[1])
    else:
        b.prevent_private()
        if args == ["--check"]:
            first.summary(verified())
        elif args == ["--prepare"]:
            print("verified", prepare()[0])
        elif args in (["--private"], ["--export"]):
            token, waves, before = prepare()
            if args[0] == "--private":
                first.summary(study.verify(NEXT, token, waves, before, private=True))
            else:
                first.transfer_files(NEXT, token, permit, waves, before)
        else:
            raise SystemExit(
                "Use --disclose with archive digest, --prepare, --private, --export or --check"
            )
