"""Audit rankers and first-wave histories before considering any writer."""
import sys

from archive_client import HERE, document, home, need, pack, put, read, sha
from prior_pool import EARLIER
import position_view as projection
import matrix_review
import full_wave as pool
import replay_wave as replay
import read_controls
import teaching

LOCK = HERE / "teaching.lock"
LABELS = HERE / "demonstrations.lock"
CAPACITY = HERE / "training.json"
METHODS = ("TEACHING.md", "full_wave.py", "replay_wave.py", "teach_intake.py", "test_full_wave.py")
COMMON = ("EDITS.md", "OUTCOMES.md", "TEACHING.md", "WRITING.md", "teaching.py",
          "read_controls.py", "casebooks.py", "read_casebooks.py")


def spec(key):
    status = document(projection.STATUS, key)
    context = document(projection.LOCK, status["lock"])
    need(read(projection.LOCK) == projection.spec(context["sample"], context["audit"]))
    need(status["rows"]["teaching"] == 1566)
    checks = {k: sha(read(HERE / k)) for k in METHODS}
    checks["independent_reader.py"] = sha(read(projection.old.PREVIOUS / "independent_reader.py"))
    return pack(dict(positions=key, files=checks, common={k: sha(read(EARLIER / k)) for k in COMMON}))


def path():
    return home() / "examples.json"


def matrices(key):
    position = document(LOCK, key)["positions"]
    need(read(LOCK) == spec(position))
    vectors = document(projection.STATUS, position)["data"]
    y = document(LABELS)
    need(y["plan"] == key and y["status"] == "independently_reproduced")
    x = document(projection.private("teaching"), vectors["teaching"])
    groups = document(projection.private("groups"), vectors["groups"])
    return x, document(path(), y["examples"]), groups


def apply(key):
    position = document(LOCK, key)["positions"]
    need(read(LOCK) == spec(position))
    sealed = document(projection.STATUS, position)
    allocation = document(projection.LOCK, sealed["lock"])["sample"]
    case, source = projection.allocation(allocation)
    primary = projection.build(case, projection.source.verified(source), "teaching")
    copy = matrix_review.stage(position, "teaching")
    need(pack(primary) == pack(copy) and len(copy) == 783)
    need(all(set(v) == {"support", "target"} for v in copy.values()))
    data = pack(primary)
    return data, pack(dict(plan=key, examples=sha(data), status="independently_reproduced"))


def assess(key):
    seal = document(LABELS, key)
    x, labels, groups = matrices(seal["plan"])
    data = pool.lessons(groups, x, labels)
    base, controls, programs = teaching.baseline(data)
    read_controls.audit(x, labels, base)
    decision = None
    reasons = list(base["failures"])
    if programs is not None:
        history = pool.LargeWave(teaching.fit_articles(data["fit"]), data["first"])
        books, decision = pool.first_wave(programs, history)
        current = replay.History(x, labels)
        replay.verify_first(current, base, groups, decision)
        reasons.extend(decision["failed"])
        need(len(books) == len(teaching.BLOCKS))
    return dict(seal=key, controls=base, teaching=decision, unmet=reasons, eligible=not reasons)


def run(args):
    need(len(args) == 2)
    operation, key = args
    if operation == "--plan":
        need(not any(k.exists() for k in (path(), LABELS, CAPACITY)))
        print("teaching lock", put(LOCK, spec(key)))
    elif operation in ("--record", "--check"):
        create = operation == "--record"
        if create:
            need(not any(k.exists() for k in (path(), LABELS, CAPACITY)))
        material, status = apply(key)
        put(path(), material, create)
        print("two teaching projections", put(LABELS, status, create))
    else:
        need(operation in ("--count", "--recount"))
        record = operation == "--count"
        if record:
            need(not CAPACITY.exists())
        results = assess(key)
        print("training eligibility", results["eligible"], results["unmet"])
        if results["teaching"]:
            print("opportunities", results["teaching"]["opportunities"])
        print("training", put(CAPACITY, pack(results), record))


if __name__ == "__main__":
    run(sys.argv[1:])
