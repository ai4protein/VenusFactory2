"""One-way progression from closed authoring through frozen choices to terminal observations."""
import json
import os
from pathlib import Path
import sys

from availability import HERE, document, home, need, pack, put, read, sha
import access_archive as archive
import access_inputs as inputs
import access_packets as packets
import access_contract as schedule
import access_usage as usage
import access_opportunities as training

PLAN = HERE/"assessment.lock"
X = HERE/"observations.json"
OBSERVED = HERE/"observations.lock"
DECISIONS = HERE/"decisions.lock"
CHECKED = HERE/"decisions_replayed.lock"
Y = HERE/"outcomes.json"
RELEASED = HERE/"outcomes.lock"
SOURCES = ("SEPARATION.md", "HORIZON.md", "access_choices.py", "access_recompute.py", "test_access_choices.py",
           "access_usage.py", "test_access_usage.py", "access_inputs.py", "test_access_inputs.py",
           "access_archive.py", "test_access_archive.py", "access_assessment.py", "test_access_assessment.py",
           "MEASURES.md", "access_score.py", "access_actions.py", "access_measure.py", "test_access_score.py",
           "verify_access_score.py", "access_statistics.py", "verify_access_statistics.py", "test_access_statistics.py")
EXTRA = ("forecast_interventions.py",)


def materials(completion):
    proof, rows = usage.approved(completion)
    protocol = schedule.locked(proof["signature"])
    report = document(schedule.AUDIT, protocol["audit"])
    previous = document(training.LOCK, report["protocol"])
    inventory = document(training.intake.REPORT, previous["assignment"])
    read(training.intake.LOCK, inventory["plan"])
    return rows, proof, protocol, report, previous["assignment"], inventory


def specification(completion):
    rows, proof, protocol, current, sample_key, inventory = materials(completion)
    need(len(rows) == 156 and inventory["sample"]["sufficient"] and current["sufficient"])
    need(all(inventory["sample"]["sizes"][k] >= 64 for k in inputs.TASKS))
    return dict(completed=completion, writing=proof["signature"], teaching=protocol["audit"], inventory=sample_key,
                groups={k: inventory["sample"]["sizes"][k] for k in inputs.TASKS}, cases=180,
                tests={name: sha(read(HERE/name)) for name in SOURCES},
                strategies={name: sha(read(schedule.ENGINE/name)) for name in EXTRA})


def sealed(key):
    plan = document(PLAN, key)
    need(plan == specification(plan["completed"]))
    return plan


def messages(rows, signature, sample, teaching, *, private=False):
    """Recreate the complete prompt sequence from the numerical release."""
    result, contents = training.evaluate({k: sample["development"][k] for k in training.ROLES})
    need(dict(result, evidence=sha(pack(contents)), protocol=teaching["protocol"]) == teaching)
    panels = {k: tuple(map(training.decode, contents["records"][k])) for k in training.ROLES}
    intro = read(HERE/"writer.md").decode("ascii")
    sizes = {k: len(v) for k, v in panels.items()}
    past, previous, evidence = [], None, []
    for g in range(1, 6):
        payload, plan = packets.generate(g, signature, previous, past, panels, intro, sizes)
        file, _, _, verified = schedule.files(g)
        need(read(file) == pack(plan))
        if private:
            need(read(schedule.packet(g), plan["messages"]) == pack(payload))
        previous = sha(read(verified))
        evidence.append(plan["messages"])
        past.extend(row for row in rows if row["case"].endswith("-"+str(g)))
    need(rows == past)
    return evidence


def observe(key, create):
    plan = sealed(key)
    rows, proof, _, teaching, index, inventory = materials(plan["completed"])
    assignment, report = training.eligibility(index)
    original = training.teaching(assignment, report)
    need(original == document(home()/"teaching.json", teaching["evidence"])["records"])
    blob = inputs.assemble(assignment, inventory, report, original)
    value = json.loads(blob)
    inputs.validate(value, inventory)
    digests = messages(rows, proof["signature"], value, teaching, private=True)
    public = put(X, blob, create)
    result = dict(plan=key, observations=public, messages=digests)
    print("task sizes", plan["groups"], "packet replays", len(digests), flush=True)
    return put(OBSERVED, pack(result), create)


def masked(key):
    stored = document(OBSERVED, key)
    plan = sealed(stored["plan"])
    rows, proof, _, _, _, inventory = materials(plan["completed"])
    need(proof["signature"] == plan["writing"])
    data = document(X, stored["observations"])
    need(set(data["tasks"]) == set(plan["groups"]) and len(stored["messages"]) == 5)
    return data, inputs.validate(data, inventory), rows


def boundary(allowed, root):
    """Inside the study roots, permit only the current archive and named stage outputs."""
    files = {f.resolve() for f in allowed}
    base = home()
    need(root.parent == base and root == root.resolve())
    guarded = {base.parent, HERE.parents[2]}

    def hook(event, args):
        if event in ("subprocess.Popen", "socket.connect", "os.system", "os.exec", "os.posix_spawn"):
            raise PermissionError("no external step")
        if event != "open" or not isinstance(args[0], (str, bytes, os.PathLike)):
            return
        p = Path(os.path.abspath(os.fsdecode(args[0])))
        if any(p.is_relative_to(x) for x in guarded):
            if p.resolve() == p and (p in files or p.parent == root and p.suffix == ".z"):
                return
            raise PermissionError("outside observation stage")

    for blocked in [base/"panels.json", base/"pages"/"set-000-01.bin", X, Y, HERE/"collection.json"]:
        try:
            hook("open", (str(blocked), "r", os.O_RDONLY))
        except PermissionError:
            continue
        raise ValueError("outcomes would be accessible")
    return hook


def freeze(key, create):
    data, fits, rows = masked(key)
    root = archive.directory()
    sys.addaudithook(boundary([DECISIONS], root))
    records, counts = archive.generate(root, data, fits, rows, create)
    return put(DECISIONS, pack(dict(observed=key, summary=counts, records=records)), create)


def verify(key, create):
    frozen = document(DECISIONS, key)
    data, _, rows = masked(frozen["observed"])
    root = archive.directory()
    sys.addaudithook(boundary([CHECKED], root))
    result = archive.replay(root, data, rows, frozen["records"])
    need(result == frozen["summary"])
    evidence = dict(choices=key, results=result, verified=sum(v["records"] for v in result.values()))
    return put(CHECKED, pack(evidence), create)


def verified(key, *, original=False):
    replay = document(CHECKED, key)
    frozen = document(DECISIONS, replay["choices"])
    data, _, _ = masked(frozen["observed"])
    results = archive.counts(data["tasks"], frozen["records"])
    need(results == frozen["summary"] == replay["results"])
    need(replay["verified"] == sum(v["records"] for v in results.values()))
    if original:
        directory = archive.directory()
        archive.closed(directory, data["tasks"])
        for task, group in frozen["records"].items():
            for i, item in enumerate(group):
                archive.inspect(directory/archive.filename(task, i), item)
    return data, frozen


def release(key, create):
    data, frozen = verified(key, original=True)
    before = document(OBSERVED, frozen["observed"])
    plan = sealed(before["plan"])
    assignment, report = training.eligibility(plan["inventory"])
    values = inputs.extract(assignment, report, release="terminal")
    resulting = put(Y, pack(inputs.targets(values, data)), create)
    proof = dict(replayed=key, outcomes=resulting)
    return put(RELEASED, pack(proof), create)


def evaluated(key, *, original=False):
    seal = document(RELEASED, key)
    data, frozen = verified(seal["replayed"], original=original)
    truth = inputs.targets(document(Y, seal["outcomes"]), data)
    return data, frozen, truth


def run(args):
    need(len(args) == 3 and args[0] in ("--record", "--check"))
    create = args[0] == "--record"
    stage, key = args[1], usage.s.digest(args[2])
    order = ("plan", "inputs", "decide", "verify", "release")
    need(stage in order)
    outputs = ((PLAN,), (X, OBSERVED), (DECISIONS, archive.directory()), (CHECKED,), (Y, RELEASED))
    if create:
        need(not any(p.exists() for group in outputs[order.index(stage):] for p in group))
    if stage == "plan":
        digest = put(PLAN, pack(specification(key)), create)
    else:
        digest = dict(inputs=observe, decide=freeze, verify=verify, release=release)[stage](key, create)
    print(stage, digest, flush=True)


if __name__ == "__main__":
    run(sys.argv[1:])
