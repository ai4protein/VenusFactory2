"""Identity-only projection and date reconciliation. No XML access."""
from calendar import monthrange
from datetime import date, timedelta
from http.client import HTTPException
import json
import re
import sys
import unicodedata
from urllib.error import HTTPError, URLError

from inventory import BASE, COUNTS, RECEIPTS, QUERY
from transport import API, Client, HERE, PRIVATE, address, append, digest, lines, need, pack, stamp, write

CACHE = PRIVATE/'frame'
LOG = HERE/'search.jsonl'
PAGES = HERE/'pages.jsonl'
MAX = 1000


def normal(s):
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", s).casefold()))


def key(s):
    return digest(s.encode()) if s else None


def serials(raw):
    out = set()
    for field in raw.split(';'):
        if not field.strip():
            continue
        v = re.sub(r'[-\s]', '', field).upper()
        if not re.fullmatch('[0-9]{7}[0-9X]', v):
            return []
        if sum((8-i)*(10 if c == 'X' else int(c)) for i, c in enumerate(v)) % 11:
            return []
        out.add(v)
    return sorted(out)


def project(item, lo, hi):
    def field(k):
        value = item.get(k) or ''
        need(type(value) is str)
        return value.strip()

    pmid = field('id')
    need(field('source') == 'MED' and field('pmid') in ('', pmid))
    need(re.fullmatch('[1-9][0-9]{0,8}', pmid))
    day = field('firstPublicationDate')
    if day:
        need(lo <= date.fromisoformat(day) <= hi)
    title = field('title')
    doi = re.sub(r'^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)','',field('doi').casefold()).strip()
    kinds = re.split(r'[,;]', field('pubType').casefold())
    return dict(i=pmid, c=field('pmcid').upper(), d=key(doi), t=key(normal(title)),
                ascii=key(" ".join(re.findall("[a-z0-9]+", title.lower()))),
                date=day, serials=serials(field('journalIssn')), venue=key(normal(field('journalTitle'))),
                review=any(k.strip() == 'review' for k in kinds))


def inventory():
    counts = lines(COUNTS)
    log = lines(RECEIPTS)
    need(len(counts) == 20 and len(log) == 40)
    for j, r in enumerate(counts):
        year = 2016 + j//2
        expression = QUERY.format(year) + (' AND PUB_TYPE:"Review"' if j%2 else '')
        suffix = address(dict(query=expression, resultType='idlist', format='json', pageSize=1))
        need(r['query'] == key(suffix) and r['year'] == year)
        need(r['subset'] == ('review' if j%2 else 'all'))
        need(log[2*j]['query'] == log[2*j+1]['query'] == key(API+suffix))
        need(log[2*j]['event'] == 'start' and log[2*j+1]['event'] == 'ok')
        need(log[2*j+1]['digest'] == r['digest'])
    return {r['year']:r['count'] for r in counts[::2]}


def parse(data, term, lo, hi):
    obj = json.loads(data)
    need(not obj.get('errorMessage') and obj['request']['queryString'] == term)
    n = obj['hitCount']
    items = obj['resultList'].get('result', [])
    need(type(n) is int and n >= 0 and len(items) == min(n, MAX))
    values = [] if n > MAX else [project(x, lo, hi) for x in items]
    return n, values


def dates(lo, hi):
    mid = lo + (hi-lo)//2
    need(lo <= mid < hi, 'day cannot be divided')
    return [(lo, mid), (mid+timedelta(1), hi)]


def roster(online=False):
    totals = inventory()
    if online:
        PRIVATE.mkdir(exist_ok=True)
        CACHE.mkdir(exist_ok=True)
    need(CACHE.resolve().parent == PRIVATE.resolve() and not PRIVATE.is_symlink() and not CACHE.is_symlink())
    client = Client(LOG) if online else None
    saved = lines(PAGES)
    pages = []
    documents = []
    year_counts = {}

    def segment(lo, hi):
        n = len(pages)
        label = lo.isoformat() + '_' + hi.isoformat()
        expr = BASE + f' AND FIRST_PDATE:[{lo} TO {hi}]'
        suffix = address(dict(query=expr, resultType='lite', format='json', pageSize=MAX))
        token = key(API+suffix)
        local = CACHE/(label+'.json')
        need(not local.is_symlink())
        if n < len(saved):
            entry = saved[n]
            need(entry['period'] == label and entry['query'] == token)
        else:
            need(online and not local.exists(), 'untracked projection or missing page')
            try:
                raw = client.get(suffix)
            except (HTTPError, URLError, TimeoutError, ConnectionError, HTTPException) as exc:
                need(not client.denial and getattr(exc, 'code', None) not in (400, 404, 410)
                     and lo != hi and client.attempts[token] == 3)
                entry = dict(period=label, query=token, count=None, response=None, projection=None)
            else:
                try:
                    count, records = parse(raw, expr, lo, hi)
                except Exception as exc:
                    append(HERE/'search-errors.jsonl', dict(period=label, utc=stamp(),
                        query=token, response=digest(raw), error=type(exc).__name__))
                    raise
                projection = None
                if count <= MAX:
                    write(local, records)
                    projection = digest(pack(records))
                entry = dict(period=label, query=token, count=count, response=digest(raw),
                             projection=projection)
            append(PAGES, entry)
        pages.append(entry)
        size = entry['count']
        if size is None or size > MAX:
            need(entry['projection'] is None and not local.exists())
            child = sum(segment(a,b) for a,b in dates(lo,hi))
            need(size is None or child == size, 'slices did not reconcile')
            return child
        blob = local.read_bytes()
        need(digest(blob) == entry['projection'])
        records = json.loads(blob)
        need(len(records) == size)
        documents.extend(records)
        return size

    for y in totals:
        first = len(documents)
        observed = sum(segment(date(y, m, 1), date(y, m, monthrange(y, m)[1])) for m in range(1,13))
        need(observed == len(documents)-first)
        year_counts[y] = observed
        if online:
            print(y, observed, totals[y], len(pages), flush=True)
    need(len(pages) >= len(saved) and len(pages) == len(lines(PAGES)))
    events = lines(LOG)
    successes = {r['query']:r['digest'] for r in events if r['event'] == 'ok'}
    need(all(successes.get(v['query']) == v['response'] for v in pages))
    need(year_counts == totals, 'annual difference')
    return documents


if __name__ == '__main__':
    need(sys.argv[1:] in (['--collect'], ['--replay']))
    data = roster(sys.argv[1:] == ['--collect'])
    print('annual totals reconciled', len(data), 'projection', digest(pack(data)))
