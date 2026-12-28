"""Paired selective history replay. Units in the trace are integer hit counts."""
from fractions import Fraction as Q
from functools import lru_cache
from math import lcm
from random import Random

import independent
import mixing
from rounds import ARMS, COLUMNS, G0, Program, Rule, Versions, acquire, matrices, need, replay, sha, pack
from agent.scientist.evidence_lab.active_screening import Reading
from agent.scientist.evidence_lab.reading_editor import blend

UNIFORM = Program(dict(G0.export(), sample=1))
EQUAL = Rule((20,)*6)
ACTIONS = ("hold", "adopt", "revert")


def history_table(readings):
    return [[r.request.pool.ranks, r.request.weights, r.request.seed, r.request.pair, r.labels]
            for r in readings]


def check_replay(program, state, records, split, offer, action, gate=None, live=None):
    table = history_table(records)
    active = state.active.weights
    stack = [r.weights for r in state.earlier]
    last = state.last
    if last:
        last = (last[0],last[1].weights,last[2].weights)
    if live is not None:
        sampler, seed = live
        rng = Random(seed)
        need(all(r.request.seed == rng.getrandbits(64) for r in records))
        independent.validate_sampler(sampler.export(), active, stack, table, split, offer.weights)
    check = independent.one(program.export(), active, stack, last, table, split,
                            gate.export() if gate else None)
    need(check == (list(offer.weights), action))


def rerun(program, state, records, gate=None):
    new, offer, scores = replay(program, state, records, 3, gate=gate)
    check_replay(program, state, records, 3, offer, new.last[0], gate)
    return new, offer, scores


def run(program, state, source, seed, sampler=None):
    count = len(source)//2
    work, end, scores, _ = acquire(program, state, source, count, seed, sampler=sampler)
    need(2*count == len(source) == len(work.readings))
    check_replay(program, state, work.readings, count, work.candidate, end.last[0],
                 live=(sampler or program, seed))
    return work.readings, end, work.candidate, scores


def supervised(records, start):
    # Direct positive-part normalization. A common denominator preserves ties.
    support = [sum((Q(r.request.pool.ranks[i][j],7)-Q(1,2))*b
                   for r in records for i,b in r.centered()) for j in range(6)]
    scale = lcm(*(x.denominator for x in support))
    return blend(start, tuple(int(v*scale) for v in support), 120)


def shuffle(records, seed):
    rng = Random(seed)
    return tuple(Reading(r.request, r.labels[::-1] if rng.randrange(2) else r.labels)
                 for r in records)


def hits(records):
    return sum(sum(r.labels) for r in records)


def fingerprint(records):
    return sha(pack([[r.request.seed, r.request.weights, r.request.pair, r.labels]
                     for r in records]))


def target_reader(target):
    pools = matrices(target)
    need(len(pools) == 4)
    need(all(type(r[6]) is int and r[6] in (0, 1) for row in target for r in row))
    @lru_cache(maxsize=None)
    def count(rule):
        pairs = [rule.choose(pool) for pool in pools]
        return sum(row[i][6] for row,pair in zip(target, pairs) for i in pair)
    return count


def menu(choice, state, offer, scores, count):
    """All target outcomes remain isolated in the scorer."""
    allow_a, allow_r = (row["allowed"] for row in scores)
    h = count(state.active)
    a = count(offer) if allow_a else h
    r = count(state.previous) if allow_r else h
    action = choice.last[0]
    selected = count(choice.active)
    need(action == "hold" or (action == "adopt" and allow_a) or (action == "revert" and allow_r))
    need(selected == dict(hold=h, adopt=a, revert=r)[action])
    # Disabling rollback leaves adoption scores fixed, including the other estimate.
    no_return = a if allow_a and scores[0]["score"] > 0 else h
    best = max(h,a,r)
    return dict(action=action, hold=h, adopt=a, revert=r, selected=selected, no_return=no_return,
                allow_a=allow_a, allow_r=allow_r, regret=best-selected,
                bad_adopt=max(0,h-a) if action=="adopt" else 0,
                missed=best-h if action=="hold" else 0,
                bad_revert=max(0,h-r) if action=="revert" else 0)


def same_law(first, second):
    # Positive tickets, n > 2. Pair distributions agree iff proportional.
    a, b = first.request.weights, second.request.weights
    return all(x*b[0]==y*a[0] for x,y in zip(a,b))


def sample_changes(actual, base):
    equal = [(a,b) for a,b in zip(actual,base,strict=True) if same_law(a,b)]
    return dict(law=len(actual)-len(equal),
                jitter=sum(a.request.pair!=b.request.pair for a,b in equal),
                changed=sum(a.request.pair!=b.request.pair for a,b in zip(actual,base)))


def common(support, seed):
    initial, state, _, _ = run(G0, Versions(), support[:4], seed)
    records, end, offer, scores = run(G0, state, support[4:], seed+1)
    return initial, state, records, end, offer, scores


def comparisons(paths, support, episode, rep, count):
    """Cache repeated valid parents within an episode, never across histories."""
    need(len(support)==10)
    seed = 800000+100*episode+2*rep
    initial, state, old, start, first_offer, first_scores = common(support, seed)
    switched = shuffle(old, 970000+100*episode+rep)
    fixed = [count(p) for p in (*COLUMNS,EQUAL,supervised(old,state.active),state.active)]
    base = dict(fixed=fixed, prior=state.last[0], support=hits(initial)+hits(old),
                flips=sum(a.labels!=b.labels for a,b in zip(old,switched)),
                warm_log=fingerprint(initial), fixed_log=fingerprint(old))

    @lru_cache(maxsize=None)
    def universal(p):
        if p == G0:
            current, end, option, scores = old, start, first_offer, first_scores
            use = source = start
        else:
            current, end, option, scores = run(p, state, support[4:], seed+1)
            use = rerun(p, state, old)[0]
            source = rerun(G0, state, current)[0]
        item = dict(yield_hits=count(end.active), updater=count(use.active),
                    origin=count(source.active), support=hits(initial)+hits(current),
                    log=fingerprint(current), action=end.last[0])
        return item, current, end, option, scores

    @lru_cache(maxsize=None)
    def linked(p):
        item, current, end, option, scores = universal(p)
        altered = rerun(p, state, switched)[0]
        gated, proposal, gate = rerun(G0, state, old, gate=p)
        need(proposal == first_offer)
        if p == G0:
            both = end
            lead = state
        else:
            lead = run(p, Versions(), support[:4], seed)[1]
            both = run(p, lead, support[4:], seed+1)[1]
        return dict(**item, unordered=count(altered.active), both=count(both.active),
                    both_first=lead.last[0], both_last=both.last[0],
                    actual=menu(end,state,option,scores,count),
                    gate=menu(gated,state,first_offer,gate,count), proposal=option.weights,
                    retained=end.active.weights)

    @lru_cache(maxsize=None)
    def acquisition(p):
        current = universal(p)[1]
        base, b, _, _ = run(p, state, support[4:], seed+1, G0)
        uniform, u, _, _ = run(p, state, support[4:], seed+1, UNIFORM)
        return dict(original=count(b.active), uniform=count(u.active),
                    original_log=fingerprint(base), uniform_log=fingerprint(uniform),
                    **sample_changes(current,base))

    original = {p for line in range(3) for p in paths[line,"linked"]}

    @lru_cache(maxsize=None)
    def terminal(program):
        if program in original:
            return universal(program)[0]["yield_hits"]
        return count(run(program, state, support[4:], seed+1)[1].active)

    traces = {}
    for line in range(3):
        item = {}
        for arm in ARMS:
            family = paths[line,arm]
            item[arm] = [linked(p) if arm == "linked" else universal(p)[0] for p in family]
        item["live"] = acquisition(paths[line,"linked"][4])
        programs = paths[line, "linked"]
        item["mix"] = []
        for j, (left, right) in enumerate(zip(programs, programs[1:])):
            options = mixing.combinations(left, right)
            cube = [terminal(p) for p in options]
            need(cube[0] == item["linked"][j]["yield_hits"])
            need(cube[-1] == item["linked"][j+1]["yield_hits"])
            item["mix"].append(cube)
        traces[str(line)] = item
    return dict(common=base, paths=traces)


def prepare(policies):
    need(len(policies) == 9 and all(type(p["line"]) is int for p in policies))
    output = {(path["line"],path["arm"]):tuple(Program(code) for code in path["programs"])
              for path in policies}
    need(set(output)=={(i,arm) for i in range(3) for arm in ARMS})
    need(all(len(v)==5 and v[0]==G0 for v in output.values()))
    return output


def evaluate_episode(index, support, target, policies):
    import delayed_check
    need(all(type(r[6]) is int and r[6] in (0, 1) for row in support for r in row))
    paths = prepare(policies)
    count = target_reader(target)
    output = []
    for rep in range(8):
        row = comparisons(paths, support, index, rep, count)
        extra = {}
        for i in range(3):
            for g, item in enumerate(row["paths"][str(i)]["linked"]):
                program = paths[i,"linked"][g]
                if program not in extra:
                    extra[program] = delayed_check.check(program, support, target, index, rep)
                # Copy before adding diagnostics to a potentially shared record.
                row["paths"][str(i)]["linked"][g] = dict(item, delayed=extra[program])
        output.append(row)
    return output
