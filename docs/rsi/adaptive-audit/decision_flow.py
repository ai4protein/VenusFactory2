"""Commit and verify actions on support data without opening held questions."""
import sys

import decision_tracks as tracks
import numeric_questions as q
import paper_access as a
import request_log as log
import verify_rank
from rank_data import ROOT, Endpoint, Reference, Support, digest, need, pack
from transport import write

SCRIPTS = (
    "decision_tracks.py", "test_decision_tracks.py", "verify_rank.py", "test_verify_rank.py",
    "decision_flow.py", "test_decision_flow.py", "REPLAY.md",
    "outcome_data.py", "test_outcome_data.py", "outcome_analysis.py", "test_outcome_analysis.py",
    "independent_score.py", "test_independent_score.py", "estimate_replay.py", "test_estimate_replay.py",
)
CODES = tuple(ROOT/p for p in SCRIPTS)
SEQUENCE = (a.DECIDE, a.SUPPORT, a.ACTIONS, a.REPEAT, a.VERIFIED, a.OPEN)
STEPS = ("--plan", "--support", "--choose", "--repeat", "--verify", "--open")
STAGES = dict(zip(STEPS, SEQUENCE, strict=True))


def base_files():
    return [*log.environment(), *log.PUBLIC, a.WRITING, a.ARCHIVE, *CODES]


def verify_authors():
    plan = a.read(a.WRITING)
    archive = a.read(a.ARCHIVE)
    need(plan["client"] == a.fp(a.LAUNCH) and plan["training"] == a.fp(a.TRAIN))
    need(plan["sources"] == a.fixed(log.SOURCES))
    need(archive["contract"] == a.fp(a.WRITING) and archive["public"] == a.fixed(log.PUBLIC))
    need(archive["receipts"] == plan["slots"] == 156)
    setup = a.teaching(plan["training"])
    record = a.read(log.PUBLIC[2])
    need(record["fixed"] == setup["reference"])
    return record


def plan_body():
    verify_authors()
    return dict(archive=a.fp(a.ARCHIVE), code=a.fixed(CODES), analysis=a.fp(ROOT/"ANALYSIS.md"),
                study=a.fp(a.TRAIN), layout=list(tracks.slow.Step._fields), order=tracks.KEYS)


def chain(last, token):
    bound = a.read(a.DECIDE)
    need(pack(bound) == pack(plan_body()))
    need(a.fp(last) == token and last in SEQUENCE)
    valid = {a.DECIDE: bound}
    for step, after in zip(SEQUENCE, SEQUENCE[1:]):
        if step == last:
            break
        current = a.read(after)
        need(current["previous"] == a.fp(step) and current["plan"] == a.fp(a.DECIDE))
        valid[after] = current
    need(last in valid)
    return valid


def commit(path, item):
    need(path in SEQUENCE)
    if path != a.DECIDE:
        item = dict(plan=a.fp(a.DECIDE), previous=a.fp(SEQUENCE[SEQUENCE.index(path)-1]), **item)
    write(path, item)
    need(a.read(path) == a.read(path, digest(pack(item))))
    print(path.name, digest(pack(item)), flush=True)


def examine(files):
    for f in files:
        try:
            f.read_bytes()
        except PermissionError:
            continue
        raise ValueError("missing phase boundary")


def allowed(op):
    inputs, outputs = base_files(), []
    need(op in STEPS)
    index = STEPS.index(op)
    inputs.extend(SEQUENCE[:index])
    inputs.extend(a.phases("support") if index >= 2 else [])
    outputs.append(SEQUENCE[index])
    sets = a.phases("support" if op == "--support" else "endpoint")
    if op in ("--support", "--open"):
        inputs.extend(a.SHARDS/f.name for f in sets)
        outputs.extend(sets)
    if op == "--choose":
        outputs.extend(tracks.TRACKS)
    if op == "--open":
        inputs.extend(tracks.TRACKS)
    return inputs, outputs


def inputs():
    authors = verify_authors()
    choices = tracks.programs(authors)
    train = q.stage("fit")
    ref = Reference(train)
    need(ref.export() == authors["fixed"])
    obs = q.stage("support")
    bank = Support(obs)
    need(a.read(a.SUPPORT)["files"] == a.fixed(a.verify_set("support")))
    need(a.read(a.SUPPORT)["count"] == bank.n)
    return choices, ref, train, obs, bank


def record_tracks(versions, scalar, create):
    choices, ref, training, obs, bank = inputs()
    method = a.fp(a.DECIDE)
    info = verify_rank.support(choices, ref, training, obs, bank)
    sums = []
    for block, filename in enumerate(tracks.TRACKS):
        data = tracks.generate(block, choices, ref, bank, scalar=scalar)
        checksum = digest(tracks.bytes_of(data))
        if create:
            item = tracks.encode(block, data, method, bank.pool)
            restored = tracks.decode(item, method, block, bank.n, bank.pool)
            need(tracks.bytes_of(restored) == tracks.bytes_of(data))
            write(filename, item)
        sums.append(checksum)
        print("reconstructed" if scalar else "computed", block, flush=True)
    facts = dict(count=bank.n, pool=bank.pool, scores=info, decisions=sums)
    if create:
        commit(a.ACTIONS, dict(confirm=facts, files=a.fixed(tracks.TRACKS)))
    else:
        need(versions[a.ACTIONS]["confirm"] == facts)
        if scalar:
            need(versions[a.REPEAT]["confirm"] == facts)
        commit(a.VERIFIED if scalar else a.REPEAT, dict(confirm=facts, scalar=scalar))


def verified_tracks(versions):
    action = versions[a.ACTIONS]
    claims = action["confirm"]
    need(action["files"] == a.fixed(tracks.TRACKS))
    need(claims == versions[a.REPEAT]["confirm"] == versions[a.VERIFIED]["confirm"])
    need(versions[a.REPEAT]["scalar"] is False and versions[a.VERIFIED]["scalar"] is True)
    need(claims["count"] == versions[a.SUPPORT]["count"])
    data = versions[a.SUPPORT]
    need(data["files"] == a.fixed(a.verify_set("support")))
    for i, pin in enumerate(claims["decisions"]):
        item = a.read(tracks.TRACKS[i])
        array = tracks.decode(item, a.fp(a.DECIDE), i, claims["count"], claims["pool"])
        need(digest(tracks.bytes_of(array)) == pin)
    need(len(claims["decisions"]) == len(tracks.TRACKS))


def unique_draws(phases):
    seeds = [a.read(next(iter(a.phases(name))))["draw"] for name in phases]
    need(len(set(seeds)) == len(phases))


def open_support():
    files = a.release("support")
    unique_draws((*a.EARLY, "support"))
    rows = q.stage("support")
    need(all(set(r) == {"audit", "delay"} for r in rows))
    commit(a.SUPPORT, dict(files=files, count=len(rows)))


def open_terminal(versions):
    verified_tracks(versions)
    files = a.release("endpoint")
    unique_draws(q.PHASES)
    rows = q.stage("endpoint")
    need(len(rows) == versions[a.SUPPORT]["count"])
    need(all(set(r) == {"held"} for r in rows))
    choices, ref, _, _, _ = inputs()
    check = verify_rank.terminal(choices, ref, rows, Endpoint(rows))
    commit(a.OPEN, dict(files=files, count=len(rows), scores=check))


def main(argv):
    need(len(argv) == 2 and argv[0] in STEPS and a.hexadecimal(argv[1]))
    op, token = argv
    sources, outputs = allowed(op)
    sys.addaudithook(a.guard(sources, outputs))
    a.clear(outputs)
    a.clear((*SEQUENCE[STEPS.index(op):], a.FINAL))
    examine((a.AUTHOR/"batches.jsonl",))
    if op != "--open":
        a.clear(a.phases("endpoint"))
        examine([*a.phases("endpoint"), *(a.SHARDS/f.name for f in a.phases("endpoint"))])
    if op in ("--repeat", "--verify"):
        examine(tracks.TRACKS)
    if op == "--plan":
        a.read(a.ARCHIVE, token)
        a.clear((*a.phases("support"), *tracks.TRACKS))
        commit(a.DECIDE, plan_body())
        return
    stages = chain(SEQUENCE[STEPS.index(op)-1], token)
    if op == "--support":
        open_support()
    elif op == "--open":
        open_terminal(stages)
    else:
        record_tracks(stages, op == "--verify", op == "--choose")


if __name__ == "__main__":
    main(sys.argv[1:])
