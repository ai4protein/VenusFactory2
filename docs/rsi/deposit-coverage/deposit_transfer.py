"""Bridge the completed experiment to the new journal allocation, one information set at a time."""
import sys

from deposit_service import HERE, STUDY, document, home, need, pack, put, read, sha
sys.path.insert(0, str(HERE.parents[2]/"src"))

import check_deposit as sample
import deposit_inputs as inputs
import deposit_paths as paths
import access_assessment as primary
import access_measure as score
import check_public_access as checks
import verify_access_score as verify
from access_schema import digest

WRITING = "3deffb3a17339f868ebefb8dda03d3e83164a56b96d44ac1d4881aaf6fa6630a"
SOURCES = ("SAMPLE.md", "MEASURES.md", "check_deposit.py", "test_check_deposit.py",
           "deposit_inputs.py", "test_deposit_inputs.py", "deposit_paths.py", "test_deposit_paths.py",
           "deposit_transfer.py", "test_deposit_transfer.py", "deposit_statistics.py",
           "verify_deposit_statistics.py", "test_deposit_statistics.py", "deposit_results.py",
           "check_deposit_results.py", "test_deposit_results.py")
PLAN, FIT, OBSERVED, CHOICES, MATCHED, RELEASED, TALLY = [
    HERE/(name+".lock") for name in ("transfer", "fit", "observations", "decisions", "decisions_replayed",
                                      "outcomes", "measurements")]
TRAIN, X, Y = [HERE/(name+".json") for name in ("fit", "observations", "outcomes")]
TABLE = {name: HERE/(name+".csv") for name in score.TABLES}


def design(key):
    need(key == sample.SAMPLE and sample.audit()[-1])
    earlier = primary.schedule.locked(WRITING)
    need(earlier["writers"] == 12 and earlier["slots"] == 156)
    old = tuple(primary.SOURCES)+("check_public_access.py",)
    return dict(sample=key, writing=WRITING, slots=0, minimum=32,
                study={k: sha(read(STUDY/k)) for k in old},
                engine={k: sha(read(primary.schedule.ENGINE/k)) for k in primary.EXTRA},
                files={k: sha(read(HERE/k)) for k in SOURCES})


def activate(key, original):
    plan = document(PLAN, key)
    need(plan == design(plan["sample"]))
    earlier = primary.sealed(original)
    need(earlier["writing"] == plan["writing"] and earlier["strategies"] == plan["engine"])
    need(earlier["tests"] == {k: plan["study"][k] for k in primary.SOURCES})
    info, rows = primary.usage.approved(earlier["completed"])
    need(len(rows) == 156 and info["signature"] == WRITING)
    return document(HERE/"sample.json", plan["sample"]), rows


def archive(report):
    locked = document(HERE/"allocation_readers.lock", report["protocol"])
    original = document(sample.intake.REPORT, locked["collected"])
    assignment = document(home()/"placement.json", report["assignment"])
    need({k: len(v) for k, v in assignment.items()} == report["results"]["sizes"])
    return assignment, original


def train(key, create):
    original = sha(read(primary.PLAN))
    report, _ = activate(key, original)
    placement, collected = archive(report)
    data = inputs.extract(placement, collected, phase="fit")
    _, counts, enough = inputs.ready(data, report["results"])
    signature = put(TRAIN, pack(data), create)
    print("fitting counts", counts, "continue", enough, flush=True)
    return put(FIT, pack(dict(plan=key, original=original, classes=counts, adequate=enough, fit=signature)), create)


def verified_fit(key):
    step = document(FIT, key)
    sample_data, rows = activate(step["plan"], step["original"])
    data = document(TRAIN, step["fit"])
    values, counts, enough = inputs.ready(data, sample_data["results"])
    need(step["classes"] == counts and step["adequate"] is enough)
    return sample_data, rows, data, values, enough


def observe(key, create):
    report, _, fitted, training, adequate = verified_fit(key)
    need(adequate, "insufficient outcomes in fit")
    fit = inputs.reference(training)
    placement, collected = archive(report)
    support = inputs.extract(placement, collected, phase="support")
    data = dict(support=support, reference=fit.describe(), members=inputs.members(placement),
                contact=[r["med"] for r in placement["assessment"]])
    inputs.verify(dict(fit=fitted, **data), report["results"])
    return put(OBSERVED, pack(dict(fitting=key, observations=put(X, pack(data), create))), create)


def masked(key):
    step = document(OBSERVED, key)
    report, rows, training, _, enough = verified_fit(step["fitting"])
    need(enough)
    data = document(X, step["observations"])
    fit = inputs.verify(dict(fit=training, **data), report["results"])
    return data, fit, rows, report


def decide(key, create):
    data, fit, rows, _ = masked(key)
    return paths.run(False, CHOICES, key, data["support"], fit, rows, None, create)


def replay(key, create):
    sealed = document(CHOICES, key)
    data, fit, rows, _ = masked(sealed["observed"])
    return paths.run(True, MATCHED, key, data["support"], fit, rows, sealed, create)


def ready(key):
    replayed = document(MATCHED, key)
    choices = document(CHOICES, replayed["choices"])
    data, fit, rows, report = masked(choices["observed"])
    orders = choices["records"]
    need(paths.checked(orders, len(data["support"])) == choices["summary"] == replayed["summary"])
    return data, fit, rows, orders, report


def labels(cases, size):
    need(type(cases) is list and len(cases) == size)
    for group in cases:
        inputs.common.flags(group)
    return cases


def release(key, create):
    data, _, _, _, report = ready(key)
    assignment, original = archive(report)
    truth = inputs.extract(assignment, original, phase="terminal")
    pin = put(Y, pack(labels(truth, len(data["support"]))), create)
    return put(RELEASED, pack(dict(verified=key, outcomes=pin)), create)


def released(key):
    stage = document(RELEASED, key)
    data, fit, rows, orders, _ = ready(stage["verified"])
    truth = labels(document(Y, stage["outcomes"]), len(data["support"]))
    return data, fit, rows, orders, truth


def measure(key, create):
    data, fit, rows, orders, truth = released(key)
    sources = paths.confirmed(data["support"], fit, rows, orders)
    files, summary = score.tabulate(sources, truth, data["reference"])
    checks.arithmetic(files, len(orders))
    pins = {k: put(p, files[k], create) for k, p in TABLE.items()}
    print("measured", summary, flush=True)
    return put(TALLY, pack(dict(release=key, files=pins, summary=summary)), create)


def bundle(key, full=False):
    stage = document(TALLY, key)
    data, fit, rows, orders, truth = released(stage["release"])
    files = {k: read(p, stage["files"][k]) for k, p in TABLE.items()}
    groups = data["support"]
    n = len(groups)
    checks.arithmetic(files, n)
    need(stage["summary"] == dict(positions=n, cells=n*180, earlier=sum(sum(item["known"]) for item in groups),
                                  later=sum(map(sum, truth))))
    if full:
        rules = paths.peer.programs(rows)
        need(verify.verify(files, groups, truth, fit.describe(), rules, orders) == n*180)
    return files, data


def run(args):
    if len(args) == 2 and args[0] == "--verify-costs":
        _, data = bundle(digest(args[1]), True)
        print("independently verified costs", 180*len(data["support"]))
        return
    need(len(args) == 3 and args[0] in ("--record", "--check"))
    create, step, key = args[0] == "--record", args[1], digest(args[2])
    phases = ("plan", "fit", "support", "decide", "replay", "release", "measure")
    files = [(PLAN,), (TRAIN, FIT), (X, OBSERVED), (CHOICES,), (MATCHED,), (Y, RELEASED), (TALLY, *TABLE.values())]
    need(step in phases)
    if create:
        need(not any(f.exists() for ff in files[phases.index(step):] for f in ff))
    if step == "plan":
        pin = put(PLAN, pack(design(key)), create)
    else:
        pin = dict(fit=train, support=observe, decide=decide, replay=replay,
                   release=release, measure=measure)[step](key, create)
    print(step, pin, flush=True)


if __name__ == "__main__":
    run(sys.argv[1:])
