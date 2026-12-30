"""Article exclusions and journal components, before any new XML is requested."""
from collections import Counter, defaultdict
import json
import re
import sys

from additional import RECENT, extra, read
from identity import key, roster
from legacy import BUNDLE, REPORT, offline
from transport import HERE, PRIVATE, digest, need, pack, write

SUMMARY = HERE/'screening.json'
OUTPUT = PRIVATE/'pool.json'
MIN, MAX = 2018, 2024


def identifier_class(s):
    if re.fullmatch('[1-9][0-9]{0,8}', s):
        return 'med'
    if re.fullmatch('PPR[0-9]+', s):
        return 'ppr'
    raise ValueError('unknown historical key format')


def index(rows):
    """Intersect protected inventory keys with this frame. No target labels."""
    records = extra()
    hits = defaultdict(set)
    lookup = json.loads(read(REPORT))['lookup']
    for label in ('numbers','titles','dois','probes'):
        data = read(BUNDLE/(label+'.dat'))
        details = lookup[label]
        need(len(data) == details['size'] and digest(data) == details['sha256'])
        if label == 'numbers':
            by_id = {r['i'] for r in rows}
            lines = data.decode('ascii').splitlines()
            need(len(lines) == details['n'])
            classes = Counter(identifier_class(v) for v in lines)
            known = json.loads(read(REPORT))['kinds']
            need(classes == {'med':known['med'], 'ppr':known['other']})
            taken = by_id.intersection(lines)
            del lines
        else:
            need(len(data) == 32*details['n'])
            if label == 'probes':
                signatures = {key(r['i']) for r in rows}
            else:
                field = 't' if label == 'titles' else 'd'
                signatures = {r[field] for r in rows if r[field]}
            target = set(map(bytes.fromhex, signatures))
            found = target.intersection(data[j:j+32] for j in range(0,len(data),32))
            taken = {v.hex() for v in found}
        hits[label] = taken
    for field, values in records.items():
        hits['extra_'+field] = values
    return hits


def prior(row, history):
    pmid = key(row['i'])
    return [k for k,v in (
        ('numbers', row['i']), ('probes', pmid), ('titles',row['t']), ('dois',row['d']),
        ('extra_med',pmid), ('extra_pmc',key(row['c'].lower())), ('extra_dois',row['d']),
        ('extra_ascii',row['ascii'])) if v and v in history[k]]


def components(rows):
    parent = {}
    def root(v):
        if v not in parent:
            parent[v] = v
        while parent[v] != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
        return v

    def fields(r):
        return [*('s/'+x for x in r['serials']), *(['n/'+r['venue']] if r['venue'] else [])]
    for r in rows:
        names = {root(x) for x in fields(r)}
        for v in names:
            parent[v] = min(names)
    return [key(root(names[0])) if (names := fields(r)) else None for r in rows]


def valid(r):
    return (re.fullmatch('PMC[1-9][0-9]*', r['c']) and r['serials'] and r['venue'] and
            r['t'] and r['ascii'] and r['d'] and r['date'])


def volume(rows):
    cutoffs = (1,2,3,4,5,6,8,10,12,16,20,24,32,50)
    n = Counter(r['cluster'] for r in rows)
    return dict(papers=len(rows), reviews=sum(r['review'] for r in rows),
                days=len({(r['cluster'],r['date']) for r in rows}),
                journals_at_least={str(k):sum(i>=k for i in n.values()) for k in cutoffs})


def screen(rows, history):
    groups = components(rows)
    counts = {f:Counter(r[f] for r in rows if r[f]) for f in ('i','c','t','d','ascii')}
    flow = Counter()
    duplicate = Counter()
    sources = Counter()
    years = defaultdict(Counter)
    pool = []
    for r,g in zip(rows,groups,strict=True):
        year = r['date'][:4]
        dup = [f for f,t in counts.items() if r[f] and t[r[f]]>1]
        historical = prior(r, history)
        duplicate.update(dup)
        sources.update(historical)
        if not valid(r):
            state = 'incomplete'
        elif dup:
            state = 'duplicate'
        elif not MIN <= int(year) <= MAX:
            state = 'period'
        elif historical:
            state = 'prior'
        else:
            state = 'eligible'
            need(g)
            pool.append(dict(r, cluster=g))
        flow[state] += 1
        years[year or 'missing'][state] += 1
    pool.sort(key=lambda r:(r['cluster'],r['date'],r['i']))
    pivots = {}
    for yr in range(2020,2024):
        a = [r for r in pool if int(r['date'][:4]) <= yr]
        b = [r for r in pool if int(r['date'][:4]) > yr]
        x,y = [Counter(r['cluster'] for r in v) for v in (a,b)]
        pivots[str(yr)] = dict(early=volume(a),late=volume(b),
                               both={str(n):sum(x[j]>=n and y[j]>=n for j in x) for n in (1,2,3,4,6,8)})
    details = dict(records=len(rows), steps=flow, by_year=years, overlaps=sources, repeated=duplicate,
                   volume=volume(pool), periods=pivots, projection=digest(pack(pool)),
                   population=digest(pack(rows)))
    return pool, details


def load():
    raw = read(OUTPUT)
    need(digest(raw) == json.loads(read(SUMMARY))['projection'])
    return json.loads(raw)


def run(build=False):
    sys.addaudithook(offline)
    rows = roster()
    pool, facts = screen(rows,index(rows))
    facts['history'] = {p.name:digest(read(p)) for p in (REPORT,RECENT)}
    if build:
        need(not OUTPUT.exists() and not SUMMARY.exists())
        write(OUTPUT,pool)
        write(SUMMARY,facts)
    need(read(SUMMARY)==pack(facts) and load()==pool)
    print('flow',dict(facts['steps']), 'volume',facts['volume'])


if __name__ == '__main__':
    need(sys.argv[1:] in (['--build'], ['--audit']))
    run(sys.argv[1:] == ['--build'])
