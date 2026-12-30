"""Every eligible native return in the old study, with separate evidence and outcome."""
from collections import Counter
import json
import sys

import retrospective as retro
from transport import HERE, digest, need, pack, write

OUTPUT = HERE/'return_slots.json'
FIELDS = ('period','journal_index','block','offer','arm','comparison','age',
          'reused_audit','terminal','gate_restore','gate_challenger','tie_first','unique_best')


def extract():
    events = []
    report = retro.extract(events)
    need(pack(report) == retro.DEST.read_bytes())
    check = json.loads((HERE/'ties.json').read_bytes())
    need(check['original']==digest(retro.DEST.read_bytes()))
    rows = []
    ids = {}
    for r in events:
        k = (r['arm'],r['edge'])
        idx = ids.setdefault(k,len(ids))
        # Reused audit and terminal prices have the same four-fold denominator.
        triple = [r['reused_sum'],r['cost_delta'],r['restore']]
        tied = r['restore']==0 and r['challenger']<=0
        rows.append([*r['unit'],r['block'],r['stage'],r['arm'],idx,r['hop'],
                     *triple,r['challenger'],int(tied),int(r['best'])])
    for arm in retro.ARMS:
        a = report['arms'][arm]['overall']
        b = check['arms'][arm]['overall']
        group = [dict(zip(FIELDS,v,strict=True)) for v in rows if v[4]==arm]
        pairs = {r['comparison'] for r in group}
        need(len(group)==a['legal'] and len(pairs)==a['directed_reviewer_pairs'])
        ties = [r for r in group if r['tie_first']]
        need(len(ties)==b['tied_for_first'] and sum(r['terminal'] for r in ties)==b['numerator'])
        need(Counter(retro.sign(r['terminal']) for r in ties)==b['delta_counts'])
    return dict(columns=list(FIELDS), denominator=report['denominator'], rows=rows)


if __name__ == '__main__':
    need(sys.argv[1:] in (['--build'], ['--check']))
    result = extract()
    if sys.argv[1:] == ['--build']:
        write(OUTPUT,result)
    need(pack(result)==OUTPUT.read_bytes())
    print(len(result['rows']), 'opportunities with four-fold and terminal loss changes')
