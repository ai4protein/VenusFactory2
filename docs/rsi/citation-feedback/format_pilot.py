"""Select a permanent set of journal exclusions for the format pilot, without policy scores."""
from collections import Counter, defaultdict
import json
import sys

from identity import key
from screen import load, SUMMARY
from transport import HERE, digest, lines, need, pack, write
from access_xml import Reader, inspect, job_key

LOG = HERE/'format.jsonl'
OUT = HERE/'format.json'
LOCK = HERE/'format.lock'


def select(pool):
    ordered = []
    used = set()
    for j, (first,last) in enumerate(((2018,2020),(2021,2024))):
        by = defaultdict(list)
        for row in pool:
            series = row['cluster']
            if first<=int(row['date'][:4])<=last and series not in used:
                by[series].append(row)
        choices = [v for v in by if len(by[v])>=4]
        choices.sort(key=lambda v:key('format-01/'+str(j)+'/'+v))
        need(len(choices)>=32)
        for series in choices[:32]:
            used.add(series)
            ordered.append(min(by[series],key=lambda r:key('format-choice-01/'+r['i'])))
    need(len(used)==len(ordered)==64)
    return dict(enumerate(ordered))


def project(i, record, meta, citing, refs, anchors):
    return dict(reason='parsed',candidates=len(refs),contexts=len(anchors),
                type='review' if meta['review'] else 'research')


def summary(raw):
    n = Counter(r.get('reason','transport') for r in raw)
    typed = Counter(r['type'] for r in raw if r.get('reason')=='parsed')
    parsed = [r for r in raw if r.get('reason')=='parsed']
    return dict(requested=len(raw), status=n, types=typed,
                at_least={str(k):sum(r['contexts']>=k for r in parsed)
                          for k in (1,2,4,6,8,10,12,16,20)})


def freeze(selected):
    files = ('markup.py','access_xml.py','format_pilot.py','FORMAT.md','transport.py',
             'screen.py','identity.py','inventory.py',SUMMARY.name)
    return dict(code={n:digest((HERE/n).read_bytes()) for n in files},
                binding=digest(pack([job_key(v) for v in selected.values()])),
                exclusion=digest(pack(sorted(r['cluster'] for r in selected.values()))))


def analyze():
    anchor = json.loads(LOCK.read_bytes())
    events = lines(LOG)
    complete,_,_,_ = inspect(events)
    need(sorted(complete)==list(range(64)))
    work = [complete[i] for i in range(64)]
    need(digest(pack([r['request'] for r in work]))==anchor['binding'])
    for r in work:
        if r.get('reason')=='parsed':
            need(12<=r['candidates']<=200 and 0<=r['contexts']<=r['candidates'])
            need(r['type'] in ('research','review'))
    return dict(audit=digest(LOG.read_bytes()),plan=digest(LOCK.read_bytes()),
                attempts=sum(r['event']=='start' for r in events),
                events=Counter(r['event'] for r in events),
                early=summary(work[:32]), late=summary(work[32:]), all=summary(work))


def run(op):
    if op != '--verify':
        selected = select(load())
        spec = freeze(selected)
        if op=='--freeze':
            need(not LOG.exists() and not OUT.exists())
            write(LOCK,spec)
            return
        need(LOCK.read_bytes()==pack(spec) and not OUT.exists())
        Reader(LOG,selected,project).run(list(selected))
        write(OUT,analyze())
    info = analyze()
    need(pack(info)==OUT.read_bytes())
    print('pilot',info['all'],info['events'])


if __name__=='__main__':
    need(sys.argv[1:] in (['--freeze'],['--read'],['--verify']))
    run(sys.argv[1])
