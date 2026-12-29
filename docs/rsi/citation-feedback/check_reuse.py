"""Count native opportunities directly from archived actions and price zero-score ties.

This cross-check does not use the state machine, signal builder, score allocator,
gate losses or the retrospective replay. It shares the validated selector interpreter,
the old input projections and the archive reader.
"""
from collections import Counter, defaultdict
from fractions import Fraction
from math import isqrt
import json
import sys

from transport import HERE, digest, need, pack, write

sys.path.insert(0, str(HERE.parent/'reviewer-upgrades'))
import gate_release as src
from contest import ARMS, ORDER
from folds import AUDIT, DEN
from agent.scientist.evidence_lab.offline_replay import _evaluate
from agent.scientist.evidence_lab.program_judge import FIELDS

DEST = HERE/'ties.json'
M = 10**6


def signed(d):
    return 'positive' if d > 0 else ('negative' if d < 0 else 'zero')


def compare(current, other, actions, positions, denom):
    if other is None:
        return [0]*5
    u = [a-b for a,b in zip(positions[current],positions[other], strict=True)]
    mean = Fraction(sum(u),4)
    variance = sum((z-mean)**2 for z in u)/12
    squared = variance*M*M/(denom**2)
    low = isqrt(int(squared))
    midpoint = Fraction((2*low+1)**2,4)
    rounded = low + int(squared > midpoint or (squared == midpoint and low%2))
    a, b = actions[current], actions[other]
    return [round(M*mean/denom), rounded, 250000*sum(x>0 for x in u),
            round(Fraction(M*sum(l != r for l,r in zip(a,b,strict=True)),len(a))),
            round(Fraction(M*(a.count("0")-b.count("0")),len(a)))]


def score(expr, left, right):
    data = [Fraction(x,M) for p in zip(left,right,strict=True) for x in p]
    return round(M*max(-1,min(1,_evaluate(expr,dict(zip(FIELDS,data,strict=True))))))


def price(ledger, panel, frame, y):
    # Recover profiles directly by evaluating each archival program on every hidden fold.
    actions = panel['review']
    columns = {}
    for r in set(ledger.reviewers):
        columns[r] = [sum(row[2][r.choose(tuple(row[1][k]))][k] for row in frame)
                      for k in range(4)]
    costs = [sum(test[int(c)] for test,c in zip(y,seq,strict=True)) for seq in actions]
    denom = len(frame)*DEN//4
    profiles = [columns[r] for r in ledger.reviewers]
    for i, ((block, arm), path) in enumerate(zip(ORDER, panel['paths'],strict=True)):
        stack = [0]
        for stage, action in enumerate(path['runs']['native']):
            draft = 2 + i*4 + stage
            candidate = ledger.offers[draft-2]
            current = stack[-1]
            active = ledger.drafts[current-2] if current else None
            pair = (active.review,active.gate) if active else (AUDIT,AUDIT)
            if candidate is None or (candidate.review,candidate.gate) == pair:
                need(action == ('f' if candidate is None else 't'))
                continue
            earlier = stack[-2] if len(stack)>1 else None
            members = [(ledger.drafts[n-2].review,ledger.drafts[n-2].gate)
                       if n else (AUDIT,AUDIT) for n in stack]
            novel = (candidate.review,candidate.gate) not in members
            x = compare(current,draft,actions,profiles,denom)
            z = compare(current,earlier,actions,profiles,denom)
            gate = pair[1]
            offer = score(gate.install,x,z) if novel else -M-1
            restore = score(gate.restore,x,z) if earlier is not None else -M-1
            top = max(0,offer,restore)
            need(action == ('k' if top == 0 else 'i' if top == offer else 'r'))
            if earlier is not None:
                delta = costs[current]-costs[earlier]
                yield dict(arm=arm, block=block, g=stage+1, result=signed(delta), gain=delta,
                           tied=restore == top == 0, zero=restore == 0, actual=action,
                           unique=delta>0 and (not novel or costs[earlier]<costs[draft]),
                           audit=signed(z[0]), score=signed(restore))
            if action == 'i':
                stack.append(draft)
            elif action == 'r':
                stack.pop()


def extract():
    audit = json.loads((HERE/'reused.json').read_bytes())
    ledger, _ = src.authorized(False)
    data = src.inputs(src.TEST)
    source = src.load()
    ctx = source['prior'], *src.contexts(source, True)
    frames = src.blind(data,ctx)
    y = src.terminal(data,frames,ctx)
    lock = json.loads(src.LOCK.read_bytes())
    need(lock['input_digest'] == src.digest(src.pack(frames)))
    by = defaultdict(list)
    for h, batches in enumerate(zip(lock['periods'], frames, y, strict=True)):
        for j, args in enumerate(zip(*batches,strict=True)):
            for row in price(ledger,*args):
                by[row['arm']].append(dict(row, period=h, unit=(h,j)))
    results = {}
    for arm in ARMS:
        records = by[arm]
        check = audit['arms'][arm]['overall']
        need(check['legal'] == len(records))
        for k, col in [('gain_sign','result'), ('restore_score','score'), ('audit','audit')]:
            need(check[k] == Counter(r[col] for r in records))
        need(check['uniquely_best'] == sum(r['unique'] for r in records))
        need(check['difference_sum'] == sum(r['gain'] for r in records))
        need(not any(r['actual'] == 'r' for r in records))
        def summarize(group):
            selected = [r for r in group if r['tied']]
            units = Counter()
            for r in selected:
                units[r['unit']] += r['gain']
            need(all(r['actual'] == 'k' for r in selected))
            return dict(legal=len(group), zero=sum(r['zero'] for r in group),
                        tied_for_first=len(selected), delta_counts=Counter(r['result'] for r in selected),
                        journals=len(units), journal_signs=Counter(map(signed,units.values())),
                        uniquely_best=sum(r['unique'] for r in selected), numerator=sum(units.values()),
                        range_without_one=[sum(units.values())-v for v in (max(units.values(), default=0),
                                                                          min(units.values(), default=0))])
        results[arm] = dict(overall=summarize(records),
                            periods=[summarize([r for r in records if r['period']==p]) for p in range(2)],
                            stages=[summarize([r for r in records if r['g']==g]) for g in range(2,5)])
    return dict(denominator=DEN*9, arms=results, original=digest((HERE/'reused.json').read_bytes()))


if __name__ == '__main__':
    need(sys.argv[1:] in (['--build'], ['--check']))
    result = extract()
    if sys.argv[1:] == ['--build']:
        write(DEST, result)
    need(DEST.read_bytes() == pack(result))
    for a, d in result['arms'].items():
        print(a,d['overall'])
