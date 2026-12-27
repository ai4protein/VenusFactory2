import access as a
import json
from collections import Counter

def check(year):
    q=a.QUERY.replace("OPEN_ACCESS:Y","OPEN_ACCESS:N").format(year)
    query=a.url.urlencode(dict(query=q,resultType="lite",format="json",pageSize=5))
    response=json.loads(a.fetch("search?"+query,"index-count-"+str(year)))
    total=response["hitCount"]
    flags=dict(Counter(r.get("isOpenAccess","missing") for r in response.get("resultList",{}).get("result",[])))
    a.log("counts",year=year,n=total,flags=flags)
    print(year,total,flags,flush=True)
with a.ThreadPoolExecutor(max_workers=3) as workers:
    list(workers.map(check,[2011,2015,2016,2017,2022,2023,2024]))
