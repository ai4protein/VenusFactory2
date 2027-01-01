"""Freeze the response to the last error without accessing the terminal outcome."""
from hashlib import sha256
import sys

import editions as e
from editions import HERE, need, pack
import evaluation_gate as gate
import feedback
import terminal_paths
import verify_terminal as peer
import access_error_memory as original
import verify_error_memory as independent
import last_events as events

LOCK = HERE/"signals.lock"
LOCAL = ("LAST_ERROR.md", "last_review.py", "last_events.py", "signal_cost.py", "test_last_review.py")
OLD = {
    "access_error_memory.py":"72e343204022d6113e5486e7e1a5f2af8a3e6b67ac0b9bedf46785adcd920b18",
    "verify_error_memory.py":"e9177b5a034d8fdb9212d51defff33afc74ba83c45de6a71681a03a4b84aaa04",
}


def primary(episode, cases, version, stored):
    rules = tuple(feedback.p.Rule.parse(v) if v is not None else None for v in version)
    if cases == "J":
        reviewers = (feedback.current(rules),)
        steps = feedback.d.advise(reviewers[0], episode.path)
    else:
        reviewers = feedback.offer(rules, teaching=False)
        steps = feedback.d.succession(feedback.task(episode), reviewers)
    need(pack([x.export() for x in steps]) == pack(stored), "ordinary review changed")
    history = tuple(s.grade((y,)) for s, y in zip(steps[:3], episode.known[1:], strict=True))
    return original.intervene(reviewers[steps[-1].actor], history, steps[-1])


def secondary(index, episode, cases, version, stored):
    known = episode.known
    if cases == "J":
        actors = [peer.fallback(version)]
        inputs = [list(row) for row in episode.values]
        journey = peer.alg.journey(known, inputs, actors, rotation=index%4)
    else:
        actors = [version[0] or peer.alg.ZERO] + [None]*(5-len(version)) + list(version[1:])
        x = peer.oracle.view(episode.cases)
        inputs = [peer.oracle.predict(x, known, r)[1] if r else None for r in actors]
        journey = peer.alg.journey(known, inputs, actors)
    need(pack(peer.alg.entries(journey)) == pack(stored), "different ordinary review")
    return [row for row in independent.evaluate(journey, known, actors) if row[0] == 3]


def one_paper(episode, rules, reference, alternate):
    index = reference["index"]
    programs = reference["programs"]
    need(set(programs) == set(rules))
    answers = {}
    for name, versions in rules.items():
        report = {}
        for method in ("J", "E"):
            steps = programs[name]["traces"][method]
            if alternate:
                changes = secondary(index, episode, method, versions, steps)
            else:
                changes = primary(episode, method, versions, steps)
            terminal = steps[-1]
            for change in changes:
                turn, previous, option, _, baseline, *tests = change
                need(turn == 3 and previous == steps[2][3])
                need(baseline == [terminal[2][option-1], terminal[3]])
                need(len(tests) == 2 and option in (1, 2))
                for result in (baseline, *tests):
                    selected = terminal[4][result[1]]
                    need(selected and len(selected) == 1)
                    result.append(selected[0])
            report[method] = sorted(changes, key=lambda entry:entry[2])
        answers[name] = report
    return answers


def replay(key, alternate, *, flags=None):
    for name, expected in OLD.items():
        e.read(e.OLDER/name, expected)
    sealed = gate.certified(key)
    projection = sealed["projection"]
    rows, _, _, episodes, _, _ = gate.released(sealed["observations"])
    need(gate.ledger.receipt(rows) == projection["writing"])
    rules = peer.registry(rows) if alternate else terminal_paths.histories(rows)
    original_hash, revised_hash, length = sha256(), sha256(), 0
    records = gate.ledger.stream(gate.files()[1])
    totals = events.Counts()
    need(flags is None or len(flags) == len(episodes))
    for i, (episode, (reference, raw)) in enumerate(zip(episodes, records, strict=True)):
        need(reference["index"] == i)
        original_hash.update(raw)
        length += len(raw)
        cases = one_paper(episode, rules, reference, alternate)
        revised_hash.update(pack([i, cases]))
        totals.include(i, cases, None if flags is None else flags[i])
    need(length == projection["bytes"] and original_hash.hexdigest() == projection["sha256"])
    sources = [HERE/f for f in LOCAL] + [e.OLDER/f for f in OLD]
    log = dict(replay=key, predictions=projection["sha256"], scripts=e.ledger(sources),
               changes=revised_hash.hexdigest(), manuscripts=len(episodes), counts=totals.exposure())
    return log, totals


def main(args):
    need(__debug__ and len(args) == 2 and args[0] in ("--record", "--check"))
    sys.addaudithook(e.offline)
    key = gate.plan.schedule.digest(args[1])
    create = args[0] == "--record"
    if create:
        gate.ensure_closed(4)
        need(not LOCK.exists())
    result, _ = replay(key, alternate=not create)
    if create:
        gate.ensure_closed(4)
    print("last update", gate.plan.save(LOCK, result, create))


if __name__ == "__main__":
    main(sys.argv[1:])
