"""Exchange forecasting and review functions without reading terminal flags."""
from dataclasses import replace
from functools import lru_cache
import sys

from availability import HERE, document, need, pack, put, read, sha
import access_assessment as study
import access_choices as choices
import access_inputs as inputs
import access_oracle as oracle
import access_recompute as alternate
import access_writer as w

PAIRS = ((1, 2), (2, 3), (3, 4), (4, 5), (1, 5), (3, 5))
GRID = tuple((g, g) for g in range(1, 6))+tuple(p for i, j in PAIRS for p in ((j, i), (i, j)))
OFFERS = ("absent", "retained", "returned", "declined_same", "declined_other")
LOCK = HERE/"combinations.lock"
FILES = ("PARTS.md", "access_parts.py", "access_contributions.py", "test_access_parts.py")


def original(fit, row, i, library):
    """Substitution in executable programs. The first index provides rank and the two choice scores."""
    points, known = inputs.panel(row)
    articles, _, menus = w.trials.path(fit, points, known, i)
    task = choices.t.Task(articles, known)

    @lru_cache(maxsize=1024)
    def exchange(left, right):
        rule = replace(left, probe=right.probe, update=right.update)
        direct = task.forecasts(rule)[4:]
        actions = choices.describe(choices.t.advice(rule, menus), menus)
        return direct, actions

    @lru_cache(maxsize=512)
    def sequence(slot):
        return choices.describe(choices.t.sequence(task, slot))

    result = []
    for block, arm, slots in library:
        current = {k: w.current(slots[:k]) for k in range(1, 6)}
        grid = [exchange(current[a], current[b]) for a, b in GRID]
        cold = [task.forecasts(current[k], adapt=False)[4:] for k in range(1, 6)]
        active = [sequence(w.proposals(slots[:k], training=False)) for k in range(1, 6)]
        result.append([block, arm, cold, grid, active])
    return result


def replica(profile, row, index, library):
    """Evaluate each ordered pair as separate numerical formulae and recompute every choice."""
    known = row["known"]
    _, articles, menus = alternate.conventional(profile, row["x"], known)

    @lru_cache(maxsize=1024)
    def forecast(rank, probe):
        return oracle.estimate(articles, known, dict(rank=rank, probe=probe))[:2]

    @lru_cache(maxsize=1024)
    def advice(install, restore, update):
        judge = dict(install=install, restore=restore, update=update)
        step = oracle.journey(known, menus, [judge], rotation=index % 4)
        return alternate.expand(step, menus, known)

    result = []
    for block, arm, history in library:
        recent, grid, active, cold = [], [], [], []
        for n in range(5):
            recent.append(history[n] or recent[-1])
            offers = history[:n+1]+[None]*(4-n)
            paths = [None if r is None else forecast(r["rank"], r["probe"])[1] for r in offers]
            active.append(alternate.expand(oracle.journey(known, paths, offers)))
            cold.append(forecast(recent[-1]["rank"], recent[-1]["probe"])[0][4:])
        for left, right in GRID:
            first, last = recent[left-1], recent[right-1]
            target = forecast(first["rank"], last["probe"])[1][4:]
            fixed = advice(first["install"], first["restore"], last["update"])
            grid.append([target, fixed])
        result.append([block, arm, cold, grid, active])
    return result


def label(prior, current, g):
    """Add the offer of version g+1, at one-based turn g."""
    need(type(g) is int and 1 <= g <= 4)
    need(len(prior) == len(current) == 4 and prior[:g-1] == current[:g-1])
    step = current[g-1]
    need(prior[g-1][1][1] is None and step[1][1] in (g, None))
    need(prior[g-1][0] == step[0] and prior[g-1][2:4] == step[2:4])
    end = current[-1][1][current[-1][4]]
    before = prior[-1][1][prior[-1][4]]
    need(before is not None and end is not None and before < g and end <= g)
    if step[1][1] is None:
        need(prior == current)
        return "absent"
    if step[4] == 1:
        return "retained" if end == g else "returned"
    need(end < g)
    return "declined_same" if before == end else "declined_other"


def archive(tasks, references, library, compute):
    hashes = {}
    for name, groups in tasks.items():
        values = []
        for i, row in enumerate(groups):
            combinations = compute(references[name], row, i, library)
            need(len(combinations) == 36 and all(len(x[3]) == 17 for x in combinations))
            for _, _, _, _, active in combinations:
                for g in range(1, 5):
                    need(label(active[g-1], active[g], g) in OFFERS)
            values.append(sha(pack(combinations)))
            if (i+1) % 25 == 0 or i+1 == len(groups):
                print("exchanged", name, i+1, len(groups), flush=True)
        hashes[name] = values
    return hashes


def revision():
    return {f: sha(read(HERE/f)) for f in FILES}


def lock(key, create):
    need(not study.Y.exists() and not study.RELEASED.exists())
    if create:
        need(not LOCK.exists())
    sample, frozen = study.verified(key)
    data, fits, records = study.masked(frozen["observed"])
    need(data == sample)
    code = revision()
    if create:
        compute, references, library = original, fits, choices.library(records)
    else:
        compute, references, library = replica, sample["references"], alternate.programs(records)
    sys.addaudithook(study.boundary([LOCK], study.archive.directory()))
    results = archive(sample["tasks"], references, library, compute)
    proof = dict(verified=key, sources=code, pairs=PAIRS, exchanges=GRID, records=results)
    return put(LOCK, pack(proof), create)


if __name__ == "__main__":
    need(len(sys.argv) == 3 and sys.argv[1] in ("--record", "--check"))
    print("exchanges", lock(study.usage.s.digest(sys.argv[2]), sys.argv[1] == "--record"))
