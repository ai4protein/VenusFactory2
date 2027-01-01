"""Build the two private numerical message sets in offline processes."""
import sys

from archive_client import HERE, document, home, need, pack, put, read, sha
import edit_design as design
import select_evidence as match
import round_schedule as s
import replay_wave as replay

def name(phase):
    need(phase in ("one", "two"))
    return home() / ("messages_" + phase + ".json"), HERE / ("messages_" + phase + ".lock")


def initialize(key):
    record = design.approved(key)
    signature = document(match.STATUS, record["selection"])
    need(signature["passed"] is True and signature["unmet"] == [])
    comparison, inputs = match.compute(signature["lock"])
    need(pack(comparison) == pack(signature))
    cap = document(match.LOCK, signature["lock"])["training"]
    training = document(match.stage.CAPACITY, cap)
    need(training["eligible"] is True)
    vectors, marks, _ = match.stage.matrices(document(match.stage.LABELS, training["seal"])["plan"])
    history = replay.History(vectors, marks)
    source = s.Material(training, comparison, history, inputs)
    return s.Assignments(source)


def create_set(state, phase, key, previous=None, observations=None):
    need((phase == "one" and previous is None and observations is None)
         or (phase == "two" and previous is not None and observations is not None))
    need(state.index == 0 and len(state.jobs) == 72)
    if phase == "two":
        need(len(observations) == 108)
        for j in range(36):
            state.accept(observations[3*j:3*j + 3])
    messages, evidence, order = {}, {}, []
    pos = state.index
    for batch in state.jobs[pos:pos + 36]:
        planned = []
        for job in batch:
            need(job.edit == int(phase == "two") + 1)
            prior = (state.proposals[job.block, job.arm, 1],) if job.edit == 2 else ()
            raw, receipt = state.source.appendix(job, prior)
            proposal = s.prompt(raw, state.source.opening)
            need(job.key not in messages)
            messages[job.key] = proposal
            need(len(receipt["locations"]) == 6 and sum(receipt["counts"].values()) == 6)
            evidence[job.key] = receipt
            planned.append([job.key, sha(proposal.encode())])
            if not prior:
                body = pack({k: v for k, v in raw.items() if k != "examples"})
                need(state.shared.setdefault(job.block, body) == body)
        order.append(planned)
    lengths = [len(x) for x in messages.values()]
    need(len(messages) == 108 and len(evidence) == 108 and len(order) == 36)
    need(len(state.shared) == 12)
    need([[job for job, _ in batch] for batch in order] == design.schedule(phase))
    inputs = pack(messages)
    record = dict(phase=phase, signed=key, earlier=previous, order=order, messages=sha(inputs),
                  evidence=evidence, shortest=min(lengths), longest=max(lengths), unique=len(set(messages.values())))
    return inputs, pack(record)


def verified_rows(phase, key):
    checked = document(HERE / ("verified_" + phase + ".lock"), key)
    need(checked["phase"] == phase and checked["verified"] == 108)
    seal = document(HERE / ("closed_" + phase + ".lock"), checked["closed"])
    need(seal["phase"] == phase and seal["records"] == checked["records"])
    plan = document(name(phase)[1], seal["plan"])
    ledger = document(HERE / ("charged_" + phase + ".json"), seal["records"])
    rows = ledger["responses"]
    need(len(rows) == 108)
    need([[r["case"], r["request"]] for r in rows] == [r for batch in plan["order"] for r in batch])
    return rows, plan


def run(args):
    need(len(args) == 3 and args[0] in ("--record", "--check"))
    version, phase, key = args
    private, target = name(phase)
    create = version == "--record"
    if create:
        need(not private.exists() and not target.exists())
    prior, rows = None, None
    if phase == "two":
        prior = key
        rows, plan = verified_rows("one", key)
        key = plan["signed"]
    state = initialize(key)
    raw, declaration = create_set(state, phase, key, prior, rows)
    put(private, raw, create)
    print("messages", phase, 108, put(target, declaration, create))


if __name__ == "__main__":
    run(sys.argv[1:])
