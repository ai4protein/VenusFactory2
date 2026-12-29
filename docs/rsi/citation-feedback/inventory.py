"""Size inventory only. Neither search rows nor article text enter the log."""
import json
from transport import HERE, Client, address, append, lines, digest, need, stamp

BASE = ('SRC:MED AND OPEN_ACCESS:Y AND LICENSE:"cc by" AND LANG:eng AND HAS_FT:Y '
        'AND (TITLE:"protein" OR TITLE:"proteins" OR TITLE:"proteome" OR '
        'TITLE:"proteomes" OR TITLE:"proteomic" OR TITLE:"proteomics")')
QUERY = BASE + ' AND FIRST_PDATE:[{0}-01-01 TO {0}-12-31]'
COUNTS = HERE/'counts.jsonl'
RECEIPTS = HERE/'inventory.jsonl'


def scan():
    client = Client(RECEIPTS)
    old = lines(COUNTS)
    for i in range(20):
        year, subset = 2016+i//2, ('all', 'review')[i % 2]
        term = QUERY.format(year) + (' AND PUB_TYPE:"Review"' if subset == 'review' else '')
        url = address(dict(query=term, resultType='idlist', format='json', pageSize=1))
        if i < len(old):
            row = old[i]
            need(row['year'] == year and row['subset'] == subset and row['query'] == digest(url.encode()))
            continue
        data = client.get(url, 100000)
        try:
            obj = json.loads(data)
            n = obj['hitCount']
            need(type(n) is int and n >= 0 and obj['request']['queryString'] == term)
        except Exception as exc:
            append(HERE/'inventory-errors.jsonl', dict(utc=stamp(), year=year, subset=subset,
                   digest=digest(data), error=type(exc).__name__))
            raise
        append(COUNTS, dict(year=year, subset=subset, count=n, digest=digest(data),
                            query=digest(url.encode()), utc=stamp()))
        print(year, subset, n, flush=True)


if __name__ == '__main__':
    scan()
