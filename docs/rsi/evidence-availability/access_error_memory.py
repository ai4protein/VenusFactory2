"""Change only the final credit update of one alternative at a completed decision."""
from functools import lru_cache
import sys

from agent.scientist.evidence_lab import audit_policy as p
from agent.scientist.evidence_lab import forecast_review as q
from agent.scientist.evidence_lab import forecast_trajectory as t
from availability import HERE, document, need, pack, put, read, sha
import access_assessment as study
import access_choices as forward
import access_inputs as inputs
import access_recompute as replay
import access_writer as writer
import verify_error_memory as peer

LOCK = HERE/"credit.lock"
SOURCES = ("ERRORS.md", "access_error_memory.py", "verify_error_memory.py",
           "access_error_cost.py", "check_error_cost.py", "test_error_memory.py")
TYPES = {(1, True, True): "good_install", (1, True, False): "wrong_install",
         (2, True, True): "good_return", (2, True, False): "wrong_return",
         (1, False, True): "false_refusal", (1, False, False): "avoided_install",
         (2, False, True): "missed_return", (2, False, False): "avoided_return"}
ERROR = dict(wrong_install=-1000, wrong_return=-1000, false_refusal=1000, missed_return=1000)


def category(action, option, benefit):
    need(action in (0, 1, 2) and option in (1, 2))
    if action not in (0, option) or abs(benefit) < 1000:
        return None
    return TYPES[option, action == option, benefit > 0]


def intervene(rule, history, step):
    """The previous action is fixed. Recompute both scores for the next decision."""
    need(1 <= len(history) <= 3)
    previous = history[-1]
    prior = q.remember(rule, history[:-1])
    inputs = previous.settle(prior)
    need(len(previous.result) == 1 and step.menu.observed == previous.menu.observed+previous.result)
    loss = previous.losses()
    available = step.menu.evidence()
    need(q.remember(rule, history) == step.memory)
    need(p.choose(rule, available, step.memory) == step.choice)
    records = []
    for option, values in inputs.items():
        what = category(previous.choice, option, loss[0]-loss[option])
        if what is None:
            continue
        need(values["e"] == ERROR.get(what, 0))
        original = step.memory[option-1]
        need(original == rule.credit(values))
        row = [len(history), previous.choice, option, what, [original, step.choice]]
        for excluded in ("e", "ylej"):
            change = dict(values)
            for key in excluded:
                change[key] = 0
            new = rule.credit(change)
            pair = list(step.memory)
            pair[option-1] = new
            choice = p.choose(rule, available, tuple(pair))
            row.append([new, choice])
        records.append(row)
    return records


def follow(steps, rules, known):
    past, result = (), []
    for j, step in enumerate(steps):
        if j:
            result.extend(intervene(rules[step.actor], past, step))
        if j < 3:
            past += (step.grade(known[j+1:j+2]),)
    return result


def primary(reference, source, facts, policies):
    points, known = inputs.panel(source)
    articles, _, menus = writer.trials.path(reference, points, known, facts["index"])
    example = t.Task(articles, known)

    @lru_cache(maxsize=256)
    def common(rule):
        path = t.advice(rule, menus)
        return forward.describe(path, menus), follow(path, (rule,), known)

    @lru_cache(maxsize=256)
    def active(slots):
        path = t.sequence(example, slots)
        return forward.describe(path), follow(path, slots, known)

    report = []
    positions = iter(facts["results"])
    for b, arm, library in policies:
        for g in range(1, 6):
            stored = next(positions)
            need([b, arm, g] == [stored[k] for k in ("block", "arm", "generation")])
            offers = library[:g]
            one, x = common(writer.current(offers))
            two, y = active(writer.proposals(offers, training=False))
            need(pack([one, two]) == pack([stored["common"], stored["active"]]))
            report.append([b, arm, g, x, y])
    need(len(report) == 180 and next(positions, None) is None)
    return report


def revision():
    return {name: sha(read(HERE/name)) for name in SOURCES}


def lock(key, create):
    need(not study.Y.exists() and not study.RELEASED.exists())
    if create:
        need(not LOCK.exists())
    sample, frozen = study.verified(key)
    data, fits, records = study.masked(frozen["observed"])
    need(data == sample)
    sources = revision()
    if create:
        build, ref, rules = primary, fits, forward.library(records)
    else:
        build, ref, rules = peer.alternative, sample["references"], replay.programs(records)
    directory = study.archive.directory()
    sys.addaudithook(study.boundary([LOCK], directory))
    tasks = {}
    for name in inputs.TASKS:
        table = []
        for index, (source, facts) in enumerate(study.archive.stream(name, sample, frozen["records"])):
            need(index == facts["index"])
            table.append(sha(pack(build(ref[name], source, facts, rules))))
            if len(table) % 32 == 0:
                print("processed", name, len(table), flush=True)
        need(len(table) == len(sample["tasks"][name]))
        tasks[name] = table
    proof = dict(verified=key, sources=sources, records=tasks)
    return put(LOCK, pack(proof), create)


if __name__ == "__main__":
    need(len(sys.argv) == 3 and sys.argv[1] in ("--record", "--check"))
    print("credit", lock(study.usage.s.digest(sys.argv[2]), sys.argv[1] == "--record"))
