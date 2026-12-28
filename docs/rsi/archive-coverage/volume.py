"""Measure volume only. No titles or outcome summaries."""
import json
from concurrent.futures import ThreadPoolExecutor
import library
import access as a

QUERY = a.QUERY.replace("OPEN_ACCESS:Y AND ","")


def counts(year):
    q = QUERY.format(year)+f" AND FIRST_PDATE:[{year}-01-01 TO {year}-12-31]"
    url = a.url.urlencode(dict(query=q,resultType="idlist",format="json",pageSize=1))
    data = json.loads(a.fetch("search?"+url,"census-"+str(year)))
    n = data["hitCount"]
    a.need(type(n) is int and n>0)
    a.log("count",year=year,total=n)
    print(year,n,flush=True)


if __name__=="__main__":
    from pathlib import Path
    a.ROOT = Path.cwd().resolve()
    a.need(library.HERE.parents[2] not in (a.ROOT,*a.ROOT.parents))
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(counts,range(1996,2008)))
