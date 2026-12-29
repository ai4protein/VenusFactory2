"""Public cross-check of the search tree and the reported exclusion accounting."""
from collections import Counter
from datetime import date, datetime, timedelta
import json
import re
from urllib.parse import urlencode

from identity import LOG, PAGES, inventory, MAX
from inventory import BASE
from screen import SUMMARY
from transport import API, digest, lines, need, pack

DAY = timedelta(days=1)


def signature(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value)


def check_events(receipts):
    need(len(receipts)%2 == 0)
    by_query = {}
    elapsed = None
    previous = None
    for l,r in zip(receipts[::2], receipts[1::2],strict=True):
        k = l['query']
        need(signature(k) and k == r['query'] and l['event'] == 'start')
        need(r['event'] in ('ok','failed','interrupted'))
        ts, end = (datetime.fromisoformat(x['utc']) for x in (l,r))
        need(ts <= end and ts.utcoffset() == end.utcoffset() == timedelta())
        need(elapsed is None or elapsed <= ts)
        if previous is not None:
            need((ts-previous).total_seconds() >= .649)
        previous, elapsed = ts,end
        trail = by_query.setdefault(k, [])
        need(l['attempt'] == r['attempt'] == len(trail)+1 <= 3)
        need(not trail or trail[-1]['event'] != 'ok')
        if r['event'] == 'ok':
            need(signature(r['digest']) and 0 < r['size'] <= 8*1024**2)
        if r['event'] == 'failed':
            need(r['status'] not in (400,401,403,404,410,429))
        trail.append(r)
    return by_query


def check_tree(totals,pages,audit):
    need([p['query'] for p in pages] == list(audit))
    # Work backwards to ensure that each subdivision is composed of two adjacent intervals.
    complete = {}
    counts = Counter()
    for p in reversed(pages):
        a,b = map(date.fromisoformat,p['period'].split('_'))
        need(a<=b and a.month == b.month and a.year == b.year)
        expression = BASE + ' AND FIRST_PDATE:['+str(a)+' TO '+str(b)+']'
        endpoint = API+'search?'+urlencode([('query',expression),('resultType','lite'),
                                            ('format','json'),('pageSize',MAX)])
        need(p['query'] == digest(endpoint.encode()))
        events = audit[p['query']]
        terminal = events[-1]
        n = p['count']
        if n is None:
            need(p['response'] is None and terminal['event']=='failed' and len(events)==3)
            counts['exhausted'] += 1
        else:
            need(type(n) is int and n >= 0 and terminal['event']=='ok' and terminal['digest']==p['response'])
        if n is None or n>MAX:
            need(p['projection'] is None and a<b)
            mid = date.fromordinal((a.toordinal()+b.toordinal())//2)
            actual = complete.pop((a,mid)) + complete.pop((mid+DAY,b))
            need(n is None or n==actual)
            counts['divisions'] += 1
        else:
            need(signature(p['projection']))
            actual = n
            counts['leaves'] += 1
        need((a,b) not in complete)
        complete[a,b]=actual
    by_year = Counter()
    for (a,b),n in complete.items():
        need(a.day==1 and (b+DAY).month!=a.month and a.year in totals)
        by_year[a.year] += n
    need(by_year == totals and len(complete)==12*len(totals))
    return counts


def check_screen(report,totals):
    per_year = Counter()
    flow = report['steps']
    for y,steps in report['by_year'].items():
        need(all(type(n) is int and n>=0 for n in steps.values()))
        if y!='missing':
            need(int(y) in totals and sum(steps.values())<=totals[int(y)])
            if not 2018<=int(y)<=2024:
                need(steps.get('eligible',0)==0)
            else:
                need(steps.get('period',0)==0)
        else:
            need(list(steps)==['incomplete'])
        per_year.update(steps)
    need(per_year == flow and set(flow) <= {'eligible','incomplete','prior','duplicate','period'})
    need(report['records']==sum(flow.values())==sum(totals.values()))
    need(flow['eligible']==report['volume']['papers'] and report['overlaps'])
    need(flow.get('prior',0)<=sum(report['overlaps'].values()))
    need(flow.get('duplicate',0)<=sum(report['repeated'].values()))
    def capacity(v):
        n, count = v['papers'], v['journals_at_least']
        need(0<=v['reviews']<=n and 0<=v['days']<=n)
        last = n
        for threshold in sorted(map(int,count)):
            t = count[str(threshold)]
            need(0<=t<=last and threshold*t<=n)
            last = t
    capacity(report['volume'])
    for split,p in report['periods'].items():
        for group in ('early','late'):
            x = p[group]
            capacity(x)
            e = sum(v.get('eligible',0) for y,v in report['by_year'].items() if y!='missing'
                    and (int(y)<=int(split))==(group=='early'))
            need(e==x['papers'])
        for k,t in p['both'].items():
            need(0<=t<=min(p[side]['journals_at_least'][k] for side in ('early','late')))
    for name, verdict in report['history'].items():
        need(name in ('legacy.json','additional.json'))
        need(digest((SUMMARY.parent/name).read_bytes())==verdict)
    need(len(report['history'])==2)
    need(all(signature(report[name]) for name in ('projection','population')))


if __name__=='__main__':
    annual = inventory()
    audit = check_events(lines(LOG))
    status = check_tree(annual,lines(PAGES),audit)
    data = json.loads(SUMMARY.read_bytes())
    need(pack(data)==SUMMARY.read_bytes())
    check_screen(data,annual)
    events = Counter(x['event'] for rows in audit.values() for x in rows)
    print('coverage',dict(status),dict(events),data['steps'])
