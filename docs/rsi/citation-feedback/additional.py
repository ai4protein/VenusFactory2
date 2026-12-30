"""Read the identity fields of later historical screens. No outcome scoring."""
from collections import Counter, defaultdict
import json
import re
import sys

from legacy import OLD, offline
from transport import HERE, digest, need, pack, write

RECENT = HERE/'additional.json'
STUDIES = {
    'reviewer-transfer': ['reviewer-transfer/ranges'],
    'program-review-projections': ['program-review/ranges'],
    'decision-updater-input': ['decision-updaters/ranges'],
    'decision-updater-issn': ['decision-updaters/identifiers', 'decision-updaters/subranges'],
    'program-audits-input': ['program-audits/ranges', 'program-audits/pages'],
}


def read(path):
    need(path.is_file() and not path.is_symlink() and not path.parent.is_symlink())
    return path.read_bytes()


def events(name):
    return list(map(json.loads, read(HERE.parent/(name+'.jsonl')).splitlines()))


def projected(study, index):
    expected = Counter(r['digest'] for s in STUDIES[study] for r in events(s) if 'digest' in r)
    n = 0
    dates = Counter()
    for file in sorted((OLD/study).glob('*.json')):
        # The two test containers are derived from the transfer frame.
        if study == 'reviewer-transfer' and file.name in {'transfer-test.json','upgrade-test.json'}:
            continue
        raw = read(file)
        pin = digest(raw)
        need(expected[pin] > 0, 'projection outside receipts')
        expected[pin] -= 1
        for fields, *_ in json.loads(raw)['rows']:
            n += 1
            dates[str(fields['p'] or '')[:4] or 'unknown'] += 1
            for k, name in [('i','med'),('c','pmc'),('t','ascii'),('d','dois')]:
                if fields.get(k):
                    need(re.fullmatch('[a-f0-9]{64}', fields[k]))
                    index[name].add(fields[k])
    need(n and not +expected)
    return dict(rows=n, years=dates)


def bibliography(index):
    base = OLD/'bibliography_private'/'annual'
    receipts = read(base/'attempts.jsonl')
    audit = json.loads(read(HERE.parent/'bibliography-review'/'search_audit.json'))
    need(digest(receipts) == audit['ledger'])
    union = set()
    files = set()
    for r in map(json.loads, receipts.splitlines()):
        if 'saved' in r:
            name = r['request']+'.json'
            need(re.fullmatch('[a-f0-9]{64}[.]json', name) and name not in files)
            files.add(name)
            raw = read(base/name)
            need(digest(raw) == r['saved'])
            union.update(json.loads(raw)['ids'])
    need(files == {p.name for p in base.glob('*.json')})
    need(audit['unions']['proteins'] == dict(n=len(union), identity=digest(pack(sorted(union,key=int)))))
    index['med'].update(digest(v.encode()) for v in union)
    return dict(distinct=len(union), batches=len(files))


def screening(index):
    rows = [r for r in events('screening-frame/retrieval') if r.get('stage') == 'progress']
    root = OLD/'screening-frame-cf0acf71'
    need(len(rows) == len(list(root.glob('chunk*.json'))) > 0)
    years = Counter()
    for j, receipt in enumerate(rows):
        data = json.loads(read(root/f'chunk{j:04}.json'))
        need(receipt['batch'] == j and receipt['state'] == 'ok')
        need(digest(pack(data['values']).rstrip(b'\n')) == data['response'] == receipt['response'])
        for row in data['values']:
            if row:
                y, _, t, d = row
                years[str(y)] += 1
                if t:
                    index['ascii'].add(t)
                if d:
                    index['dois'].add(d)
    return dict(rows=sum(years.values()), years=years)


def extra(build=False):
    index = defaultdict(set)
    info = {k:projected(k,index) for k in STUDIES}
    info['reviews'] = bibliography(index)
    info['screening'] = screening(index)
    stats = dict(coverage=info, signatures={k:dict(n=len(s), digest=digest(pack(sorted(s))))
                                          for k,s in index.items()})
    if build:
        write(RECENT, stats)
        print({k:len(v) for k,v in index.items()})
    need(read(RECENT) == pack(stats))
    return index


if __name__ == '__main__':
    sys.addaudithook(offline)
    need(sys.argv[1:] in (['--build'], ['--audit']))
    extra(sys.argv[1:] == ['--build'])
