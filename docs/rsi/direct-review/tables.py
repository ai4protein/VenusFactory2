from pathlib import Path
import json
from collections import Counter
p=Path(__file__).parent

def get(key):
    return json.loads((p/(key+'.json')).read_bytes())

def fmt(x):
    return f'{x:.6f}'

def line(*cells):
    print('|',' | '.join(str(x) for x in cells),'|')

def table(*names):
    line(*names)
    line('---', *['---:']*(len(names)-1))

def title(name):
    print('\n## '+name+'\n')

def report():
    decision=get('decisions')
    data=get("summary")['years']
    arms=get("sensitivity")
    years=('2023','2022')
    m=get('mechanisms')
    sync=get('delivery_results')
    print('# Numerical supplement for the two citation cohorts')
    print('\nLoss and savings are percentage points per period. Positive savings favor the learning arm. A row of the first table counts one request once even if multiple arms used the result. Action counts in the second table use logical slots.')
    title('Delivery')
    table('Generation','Requests','Invalid or failed','Observed input','Observed output','Observed total','Total missing')
    for g in range(1,6):
        rows=[v for k,v in decision["usage"].items() if k.startswith(f'g{g}-')]
        line('G'+str(g),len(rows),sum(bool(x["error"]) for x in rows),
             *[sum(x[k] or 0 for x in rows) for k in ('input_tokens','output_tokens','total_tokens')],
             sum(x['total_tokens'] is None for x in rows))
    print()
    table('Arm','Initialize','Accept','Reject','Rollback','Failed','Observed tokens with sharing','Total missing')
    for arm,detail in arms["exposure"].items():
        counts=Counter(v["action"] for key,series in decision["histories"].items() if key.endswith("-"+arm) for v in series)
        line(arm,*[counts[k] for k in ("initialize","accept","reject","rollback","failed")],
             detail['tokens']['total_tokens']['known'],detail['tokens']['total_tokens']['missing'])
    print('\nThe token column above counts a shared response in each recipient. These rows are not additive. A failed request has no usable proposal. The prior program remains eligible under the assigned arm.')
    title("Loss by checkpoint")
    table('Year and endpoint',*[f'G{g}' for g in range(6)])
    for y in years:
        for endpoint in ('ranking','supervisor'):
            for arm,series in data[y][endpoint]["means"].items():
                line(f'{y} {endpoint} {arm}',*map(fmt,series))
    title('All planned contrasts')
    print('Each interval uses the planned t multiplier for 30 comparisons. The common-start rows use the common-start G5 reference. The other contrasts use the ordinary G5 reference. The rightmost column is a descriptive replay that removes every proposal in a path and round where any arm lacked a usable response.\n')
    table('Year and comparator','Savings','Low','High','Synchronized savings')
    for y in years:
        for endpoint in ('ranking','supervisor'):
            for name,entry in data[y][endpoint]["contrasts"].items():
                effect=sync[y]['masked'][endpoint]['gain_pp']['g3' if name=='late' else name]
                line(f'{y} {endpoint} {name}',*map(fmt,[entry['pp'],*entry['adjusted'],effect]))
    title("Supervisor action errors")
    print('The first three counts classify decisions by the sign of terminal gain. Feasible regret compares the chosen action with the best of zero, B and B+C. Trial rate excludes A ties. The final column gives savings against rejecting all offers. Offer counts repeat documents, shared proposals and suppliers.\n')
    table('Year and checkpoint','False rejection','Harmful acceptance','Wrong withdrawal','Feasible regret','Nonzero A trials / offers','Savings vs reject')
    for y in years:
        x=arms['external'][y]
        for g,v in x['sensitivity']['pooled']['generations'].items():
            n=x['nonzero'][int(g[1:])]
            line(y+' '+g,v['false_reject'],v['false_accept'],v['false_rollback'],fmt(v['regret_pp']),
                 str(n['trials'])+' / '+str(n['offers']),fmt(n["vs_none"]))
    title('Dependence on the prior and local fitting')
    print('The rotation row averages the 15 nonidentity cyclic shifts of the method indices. Fitting gain is the reduction from the initial value before choosing among the five positions.\n')
    table('Year and quantity',*[f'G{g}' for g in range(6)])
    for y in years:
        for name,series in m[y]['prior']['means'].items():
            line(y+' '+name,*map(fmt,series))
    title('Replaying the same proposals')
    table('Year and supervisor',*[f'G{g}' for g in range(6)])
    for y in years:
        for name,series in m[y]['reselection']['means'].items():
            line(y+' '+name,*map(fmt,series))
    title('Removing an entire path')
    print('Each range spans six deletions of one target and all offers it provided to other targets. Five target paths and four donors per target remain. These are sensitivity ranges.\n')
    table('Year and comparator','Minimum saving','Maximum saving')
    for y in years:
        for name,interval in arms['external'][y]['sensitivity']['ranges'].items():
            line(y+' '+name,*map(fmt,interval))


if __name__=='__main__':
    report()
