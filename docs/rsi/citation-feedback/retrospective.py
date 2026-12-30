"""Why the installed predecessor did not return in reviewer-upgrades.

This is a post hoc diagnostic using that release alone. No new task enters.
Run in a fresh Python interpreter to isolate the sibling experiment's imports.
"""
from collections import Counter, defaultdict
import json
import sys

from transport import HERE, digest, need, pack, write

PREVIOUS = HERE.parent/'reviewer-upgrades'
sys.path.insert(0, str(PREVIOUS))
import gate_release as old
from contest import ARMS, ORDER, CODE
from gate_losses import CELL, options, prices
from pathways import Panel, State, step, scores

DEST = HERE/'reused.json'


def sign(x):
    return 'negative' if x < 0 else ('zero' if x == 0 else 'positive')


def events(ledger, records, journal, losses, unit):
    panel = Panel(records)
    need(journal['review'] == [''.join(map(str, panel.stats(r).actions)) for r in ledger.reviewers])
    costs = prices(journal, losses)
    for w, (block, arm) in enumerate(ORDER):
        state = State()
        edges = {}
        for g, offer in enumerate(ledger.proposals(w), 1):
            j = 4*w+g-1
            current = state.versions[-1]
            prior = state.versions[-2] if len(state.ids) > 1 else None
            x = panel.inputs(current.review, (offer or current).review, prior.review if prior else None)
            stack = tuple(4*w+i+1 if i else 0 for i in state.ids)
            forced, values = options(ledger, costs, stack, j)
            after, move = step(panel, state, offer, g)
            code = CODE[move.status]
            need(code == journal['paths'][w]['runs']['native'][g-1])
            need(forced == code if forced else code in 'kir')
            need(tuple(k is not None for k in move.alternatives) == tuple(k is not None for k in values))
            if values[2] is not None:
                source = edges[state.ids[-1]]
                need(x[1] == -source[0] and x[3] == source[2] and x[7] == source[6] and x[9] == -source[8])
                paired = list(zip(panel.stats(prior.review).folds, panel.stats(current.review).folds, strict=True))
                need(source[4] == 250000 * sum(a > b for a,b in paired))
                need(x[5] == 250000 * sum(a < b for a,b in paired))
                _, offered, rewind = scores(current.gate, x)
                challenger = offered if values[1] is not None else 0
                if rewind <= 0:
                    obstacle = 'below_keep' if rewind < 0 else 'tie_keep'
                elif rewind <= challenger:
                    obstacle = 'tie_offer' if rewind == challenger else 'below_offer'
                else:
                    obstacle = 'chosen'
                need((obstacle == 'chosen') == (code == 'r'))
                delta = values[0]-values[2]
                best = values[2] < values[0] and (values[1] is None or values[2] < values[1])
                yield dict(unit=unit, block=block, arm=arm, stage=g,
                           reused_sum=sum(b-a for a,b in paired), restore=rewind,
                           challenger=challenger,
                           edge=(unit, prior.review, current.review), hop=g-state.ids[-1],
                           audit=sign(x[1]), exact=sign(sum(b-a for a,b in paired)),
                           score=sign(rewind), obstacle=obstacle, cost_delta=delta,
                           installed=code == 'i', best=best)
            if move.status == 'install':
                edges[g] = x
            state = after


def summarize(rows):
    def count(k):
        return dict(Counter(row[k] for row in rows))
    repeated = defaultdict(list)
    for r in rows:
        repeated[r['edge']].append(r)
    need(all(len({(r['audit'], r['exact'], r['cost_delta']) for r in v}) == 1 for v in repeated.values()))
    return dict(legal=len(rows), journals=len({r['unit'] for r in rows}),
                helpful_journals=len({r['unit'] for r in rows if r['cost_delta'] > 0}),
                by_offer=count('stage'), age=count('hop'), audit=count('audit'), exact=count('exact'),
                restore_score=count('score'), obstruction=count('obstacle'),
                installed=sum(r['installed'] for r in rows),
                uniquely_best=sum(r['best'] for r in rows),
                gain_sign=dict(Counter(sign(r['cost_delta']) for r in rows)),
                difference_sum=sum(r['cost_delta'] for r in rows),
                directed_reviewer_pairs=len(repeated),
                pair_gain_sign=dict(Counter(sign(v[0]['cost_delta']) for v in repeated.values())))


def extract(table=None):
    ledger, _ = old.authorized(False)
    rows = old.inputs(old.TEST)
    model = old.load()
    ctx = model['prior'], *old.contexts(model, True)
    frames = old.blind(rows, ctx)
    lock = json.loads(old.LOCK.read_bytes())
    need(old.program() == lock['method'] and old.digest(old.pack(frames)) == lock['input_digest'])
    need(old.pack(old.blind(old.changed(rows),ctx)) == old.pack(frames))
    losses = old.terminal(rows, frames, ctx)
    probes = []
    for period, group in enumerate(zip(frames, lock['periods'], losses, strict=True)):
        for i, (frame, journal, charges) in enumerate(zip(*group, strict=True)):
            probes.extend(events(ledger, frame, journal, charges, (period,i)))
    if table is not None:
        table.extend(probes)
    data = {}
    for arm in ARMS:
        selected = [r for r in probes if r['arm'] == arm]
        data[arm] = dict(overall=summarize(selected),
                         by_period=[summarize([r for r in selected if r['unit'][0] == p]) for p in (0,1)],
                         by_audit={s:summarize([r for r in selected if r['audit'] == s])
                                   for s in ('positive','zero','negative')},
                         by_terminal={s:summarize([r for r in selected if sign(r['cost_delta']) == s])
                                      for s in ('positive','zero','negative')})
    first = data[ARMS[0]]['overall']
    need((first['legal'], first['uniquely_best'], first['helpful_journals']) == (576,190,13))
    need(first['gain_sign'] == dict(positive=231, zero=154, negative=191))
    return dict(denominator=CELL, arms=data, sources={p.name:digest(p.read_bytes())
                                                     for p in (old.LOCK,old.TEST,old.FLOW)})


if __name__ == '__main__':
    need(sys.argv[1:] in (['--build'], ['--check']))
    analysis = extract()
    if sys.argv[1:] == ['--build']:
        write(DEST, analysis)
    need(DEST.read_bytes() == pack(analysis))
    for arm, row in analysis['arms'].items():
        print(arm, row['overall'])
