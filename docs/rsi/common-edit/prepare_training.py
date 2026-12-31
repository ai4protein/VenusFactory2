"""Authorize only the fitting and demonstration articles and check training feasibility."""
import sys

from literature_http import HERE, document, home, need, pack, put, read, sha
import projection
import read_positions
import read_controls
import teaching
import casebooks
import read_casebooks

LOCK = HERE / "teaching.lock"
LABELS = HERE / "demonstrations.lock"
CAPACITY = HERE / "training.json"
METHODS = ("teaching.py", "casebooks.py", "read_controls.py", "read_casebooks.py",
           "test_teaching.py", "test_case_replay.py", "test_prepare.py", "prepare_training.py", "TEACHING.md")


def spec(key):
    status = document(projection.STATUS, key)
    context = document(projection.LOCK, status["lock"])
    need(read(projection.LOCK) == projection.spec(context["sample"]))
    need(status["rows"]["teaching"] == 126)
    checks = {k: sha(read(HERE / k)) for k in METHODS}
    checks["independent_reader.py"] = sha(read(projection.old.PREVIOUS / "independent_reader.py"))
    return pack(dict(positions=key, files=checks))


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
    primary = projection.build(case, projection.sample.verified_articles(source), "teaching")
    copy = read_positions.stage(position, "teaching")
    need(pack(primary) == pack(copy) and len(copy) == 63)
    need(all(set(v) == {"support", "target"} for v in copy.values()))
    data = pack(primary)
    return data, pack(dict(plan=key, examples=sha(data), status="independently_reproduced"))


def assess(key):
    seal = document(LABELS, key)
    x, labels, groups = matrices(seal["plan"])
    data = teaching.lessons(groups, x, labels)
    base, controls, programs = teaching.baseline(data)
    read_controls.audit(x, labels, base)
    decision = None
    reasons = list(base["failures"])
    if programs is not None:
        history = teaching.Scores(teaching.fit_articles(data["fit"]), data["first"])
        books, decision = casebooks.first_wave(programs, history)
        current = read_casebooks.History(x, labels)
        read_casebooks.verify_first(current, base, groups, decision)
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
